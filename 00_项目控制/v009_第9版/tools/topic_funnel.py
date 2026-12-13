"""Batch exploration and competitive selection through the 6.0C topic entry."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import re
from urllib.parse import urlsplit
from pathlib import Path
import shutil
import subprocess

import staged_topic as topic
from codex_literature import cli_environment, cli_executable, web_url
from call_usage import enforce as enforce_token_budget, meter

MIN_MATERIALS = 30
MIN_DOMAINS = 5
MIN_CANDIDATES = 10
SHORTLIST = 3
EXPLORATION_ROUNDS = 3

OBSERVE = (
    "只用原生网页工具打开公开亲历正文。不预设领域，不检索学术文献。"
    "逐条记录 id、event_key、domain、url、locator、context、action、result、social_tension、limits。"
    "目标是至少30个独立事件、至少5个不同生活领域，广泛探索后按经验情境归类。"
    "搜索摘要、新闻转载、重复事件和访问失败不计，优先不同页面。"
    "发现场域与备选场域的可追溯亲历都可以收录。"
    "输出 JSON {materials:[...]}，不够就诚实记录。历史材料仅用于去重。"
)

CANDIDATES = (
    "从材料全集形成至少10个实质不同的课题，不查学术文献。保留独立的核心问句、具体问句、"
    "理论解释价值、竞争解释和研究设计。每题完整遵照下方6.0C运行任务制作 packet。"
    "统一复用已核验材料，reality.sources 每个来源需用 material_id 引用、沿用 URL 与原文定位。"
    "event_packet 每个事件也记录 material_id，源ID映射必须对应该材料 URL。"
    "只在已实际观察到目标场域新事件时转场。输出 JSON {candidates:[{id,packet}]}，id 用 C01 等短英文编号。"
)

COMPARE = (
    "你是独立社会学横评者。一次通读候选全集后一起判断，禁止检索。"
    "逐题比较重要性、解释深度、经验张力、理论对话空间和场域代表性。"
    "在 reason 明确相对其他候选的优势或不足及留汰理由。材料易得不能补偿问题平庸。"
    "最多保留三个，有质量者少于三个就如实返回。"
    "输出 JSON {input_sha256,decisions:[{id,decision,reason}],shortlist:[id,...]}，"
    "decision 只能是 keep 或 drop，shortlist 与 keep 一致。"
)

SELECT = (
    "通读入围的三个研究包及各自三篇核验文献后整体比较，禁止新增检索。"
    "逐题评价已有研究是否充分回答问题、可证成的学术增量、剩余理论解释空间及材料缺口。"
    "明确横向取舍，只选择最值得继续的一题，仍须写出胜者最强的反例或竞争解释及应如何核验。输出 JSON "
    "{input_sha256,decisions:[{id,decision,reason}], shortlist:[id]}，"
    "decision 只能是 keep 或 drop。"
)


CHINA_OBSERVE = OBSERVE + (
    "优先打开与中国实际社会发展相关的个人亲历，留意农村发展、教育、人口与家庭、劳动就业、"
    "城乡发展、社会保障等不同领域，也探索材料揭示的其他领域。优先中国情境和可追踪的真实互动。"
    "政策文件、新闻与转载只可补背景，不计入材料，也不能直接生成问题。"
    "保留亲历者的具体处境，禁止为贴合政策而生硬添加政策术语。"
)
VALUE_CRITERIA = (
    "首先比较社会意义、与中国重要社会发展议题的实质关联、理论解释价值和进一步研究潜力。"
    "说明个体事件如何揭示更广的社会关系或制度张力。评估解释和经验场域的适配，"
    "材料易得、实施方便或政策措辞本身均不能补偿学术价值不足。禁止检索。"
)
FIRST_SCREEN = COMPARE.replace(
    "最多保留三个，有质量者少于三个就如实返回。", "最多保留五个，少于五个就按实际质量返回。"
) + VALUE_CRITERIA
SECOND_SCREEN = COMPARE.replace(
    "最多保留三个，有质量者少于三个就如实返回。", "一次比较收到的全部五题，最多保留两题，少于两题就按实际质量返回。"
) + VALUE_CRITERIA
SELECT_TWO = SELECT.replace("三个研究包", "两个研究包") + (
    "若两题均缺乏学术增量或理论解释价值，可全部淘汰并返回空 shortlist。"
)


def completed_actor(path, *, web_allowed):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]
    actors = [row["thread_id"] for row in rows if row["type"] == "thread.started"]
    if len(actors) != 1 or not any(row["type"] == "turn.completed" for row in rows):
        raise ValueError("Require one completed independent invocation")
    items = [row.get("item", {}) for row in rows if row["type"] == "item.completed"]
    trace = [item for item in items if item.get("type") == "web_search"]
    if not web_allowed:
        if trace or any(item.get("type") in {"mcp_tool_call", "file_change"} for item in items):
            raise ValueError("This stage only uses the supplied evidence")
        for item in items:
            if item.get("type") == "command_execution":
                command = item.get("command", "").casefold()
                if not ("get-content" in command and "/skills/" in command and "skill.md" in command):
                    raise ValueError("Independent review must use the supplied batch")
    return actors[0], trace


def invoke_stage(folder, instruction, payload, *, web_allowed=False):
    folder.mkdir(parents=True, exist_ok=True)
    request = {"instruction": instruction, "input_sha256": topic.digest(payload), "payload": payload}
    request_path = folder / "request.json"
    result = folder / "result.json"
    log = folder / "events.jsonl"
    if request_path.exists() and topic.load(request_path) != request:
        raise ValueError(f"Stage input changed: {folder.name}")
    if result.exists() and result.stat().st_size:
        actor, trace = completed_actor(log, web_allowed=web_allowed)
        return topic.load(result), actor, trace
    enforce_token_budget(folder)
    if log.exists():
        retries = folder / "prior_invocations"
        retries.mkdir(exist_ok=True)
        archived = retries / f"attempt_{len(list(retries.glob('attempt_*'))) + 1:03}"
        archived.mkdir()
        for name in ("events.jsonl", "stderr.log", "invocation_usage.json", "result.json"):
            source = folder / name
            if source.exists():
                source.rename(archived / name)
    topic.write(request_path, request)
    config = 'web_search="live"' if web_allowed else 'web_search="disabled"'
    data = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with meter(folder, purpose=folder.name, model=None, payload=data):
        with log.open("wb") as events, (folder / "stderr.log").open("wb") as errors:
            subprocess.run([cli_executable(), "exec", "--ignore-user-config", "--ephemeral",
                            "--skip-git-repo-check", "--sandbox", "read-only", "-c", config,
                            "-c", "project_doc_max_bytes=0", "--json", "-o", str(result), "-"],
                           input=data, stdout=events, stderr=errors, env=cli_environment(),
                           check=True, timeout=900)
    actor, trace = completed_actor(log, web_allowed=web_allowed)
    return topic.load(result), actor, trace


def page_identity(url):
    address = urlsplit(web_url(url) or "")
    hostname = (address.hostname or "").removeprefix("www.")
    path = address.path.rstrip("/")
    reddit = re.search(r"/comments/([a-z0-9]+)", path)
    if reddit and (hostname == "reddit.com" or hostname.endswith(".reddit.com")):
        return "reddit.com/comments/" + reddit[1]
    return hostname + path


def open_receipts(trace, *, key=page_identity):
    opened = {}
    for event in trace:
        action = event.get("action", {})
        for row in event.get("results", []):
            viewed = re.fullmatch(r"turn[0-9]+view[0-9]+", row.get("ref_id", ""))
            rendered = re.match(r"Total lines: [1-9][0-9]*", row.get("snippet") or "")
            direct = (not row.get("ref_id") and action.get("type") in {"open_page", "find_in_page"}
                      and action.get("url") and key(action["url"]) == key(row.get("url")))
            if (row.get("url") and row.get("title") not in {"Internal Error", "Error"}
                    and (direct or viewed and rendered)):
                identity = key(row["url"])
                if identity:
                    opened[identity] = event["id"]
    return opened


def read_materials(report, trace):
    opened = open_receipts(trace)
    required = ("id", "event_key", "domain", "url", "locator", "context", "action", "result",
                "social_tension", "limits")
    accepted = []
    for row in report["materials"]:
        if not all(topic.nonempty_text(row.get(key)) for key in required):
            continue
        proof = opened.get(page_identity(row["url"]))
        if proof and web_url(row["url"]):
            accepted.append(dict(row, open_event_id=proof))
    return accepted


def inventory(rows):
    unique = {}
    urls, events = set(), set()
    for row in rows:
        event = topic.normalize(row["event_key"])
        url = page_identity(row["url"])
        if event in events or url in urls or row["id"] in unique:
            continue
        unique[row["id"]] = row
        events.add(event)
        urls.add(url)
    return unique


def breadth(materials):
    return len(materials) >= MIN_MATERIALS and len({
        topic.normalize(row["domain"]) for row in materials.values()}) >= MIN_DOMAINS


def resolve_event_references(packet, materials):
    """Compile material IDs used in a candidate into the existing event contract."""
    exchange = packet["exchange"]
    event_packet = packet["event_packet"]
    field = exchange["field_selection"]
    event_ids = {event["identity"] for event in event_packet["events"]}
    aliases = {event["material_id"]: event["identity"] for event in event_packet["events"]}
    references = [(field, key) for key in ("discovery_event_ids", "observation_event_ids")]
    references += [(row, "anchor_event_ids") for row in field["candidates"]]
    references += [(row, "event_ids") for row in exchange["candidate_screening"]["candidates"]]
    for node, key in references:
        resolved = []
        for identifier in node[key]:
            if identifier in aliases:
                identifier = aliases[identifier]
            if identifier not in event_ids:
                origin = materials[identifier]
                url = origin["url"]
                if identifier in event_packet["sources"] and event_packet["sources"][identifier] != url:
                    raise ValueError("Material ID conflicts with an existing event source")
                event_packet["sources"][identifier] = url
                event_packet["events"].append({
                    "identity": identifier, "material_id": identifier, "facts": [{
                        "source_id": identifier, "statement": origin["action"] + " " + origin["result"],
                        "use": origin["social_tension"], "key": True, "status": "single_account",
                    }],
                })
                if not any(row["material_id"] == identifier for row in packet["reality"]["sources"]):
                    packet["reality"]["sources"].append(dict(origin, material_id=identifier,
                        kind="firsthand_account", supports=origin["social_tension"]))
                event_ids.add(identifier)
            resolved.append(identifier)
        node[key] = resolved
    for event in event_packet["events"]:
        for fact in event["facts"]:
            if topic.nonempty_text(fact.get("key")):
                fact["key_label"] = fact["key"]
                fact["key"] = True


def candidate_packets(report, materials, actor, *, local=False):
    candidates = {}
    if local and len(report["candidates"]) != 2:
        raise ValueError("Local research requires exactly two candidates")
    cores = set()
    for row in report["candidates"]:
        key, packet = row["id"], deepcopy(row["packet"])
        if not isinstance(key, str) or not key.isascii() or not key.isalnum() or len(key) > 8 or key in candidates:
            raise ValueError("Each candidate needs a unique short alphanumeric ID")
        resolve_event_references(packet, materials)
        exchange = packet["exchange"]
        exchange["research_actor"] = actor
        event_packet = packet["event_packet"]
        for source in packet["reality"]["sources"]:
            origin = materials[source["material_id"]]
            if source["url"] != origin["url"] or source["locator"] != origin["locator"]:
                raise ValueError("Candidate source must match the read material")
        assigned_materials = set()
        for event in event_packet["events"]:
            material_id = event["material_id"]
            if material_id in assigned_materials:
                raise ValueError("Do not split one material into multiple candidate events")
            assigned_materials.add(material_id)
            url = materials[material_id]["url"]
            allowed = ({source["url"] for source in packet["reality"]["sources"]}
                       if local else {url})
            if url not in allowed:
                raise ValueError("Candidate event requires its primary source")
            if not all(event_packet["sources"][fact["source_id"]] in allowed for fact in event["facts"]):
                raise ValueError("Candidate event must match the read material")
        if local:
            screening = exchange["candidate_screening"]
            selected = next(row for row in screening["candidates"]
                            if row["question"] == screening["selected_question"])
            # The field observations are already declared as evidence for this question.
            selected["event_ids"] = list(dict.fromkeys(
                selected["event_ids"] + exchange["field_selection"]["observation_event_ids"]))
        comparison = topic.compare_events(event_packet)
        events = topic.firsthand_events(packet["reality"], comparison, event_packet["sources"])
        if not topic.screen_candidate_questions(exchange, events):
            raise ValueError("Batch candidates must pass the existing question screen")
        topic.validate_field_selection(exchange, events)
        screening = exchange["candidate_screening"]
        selected = next(row for row in screening["candidates"]
                        if row["question"] == screening["selected_question"])
        if not all(topic.nonempty_text(selected.get(field)) for field in ("empirical_puzzle", "design")):
            raise ValueError("Record the empirical puzzle and research design for each batch candidate")
        topic.validate_issue_plan(packet["issue_plan"])
        core = topic.normalize(exchange["academic_question"])
        if core in cores:
            raise ValueError("Compare distinct core questions")
        cores.add(core)
        candidates[key] = packet
    if not local and len(candidates) < MIN_CANDIDATES:
        raise ValueError("Review requires at least ten distinct eligible candidates")
    return candidates


def ranked(report, batch, *, maximum):
    if report.get("input_sha256") != topic.digest(batch):
        raise ValueError("Review is not bound to the entire input batch")
    rows = report["decisions"]
    if len(rows) != len(batch) or {row["id"] for row in rows} != set(batch):
        raise ValueError("The independent reviewer must account for every candidate")
    if any(row.get("decision") not in {"keep", "drop"} or not topic.nonempty_text(row.get("reason"))
           for row in rows):
        raise ValueError("Each candidate needs a substantiated comparative decision")
    shortlist = report["shortlist"]
    if (len(shortlist) > maximum or len(set(shortlist)) != len(shortlist)
            or set(shortlist) != {row["id"] for row in rows if row["decision"] == "keep"}):
        raise ValueError("Shortlist and comparative decisions disagree")
    return shortlist


def stage_literature(work, candidate, packet, *, winner=False, round_number=None):
    round_suffix = f"_r{round_number}" if round_number else ""
    run_id = f"{work.name}{round_suffix}_{candidate}"
    run = topic.run_mode.RUNS / run_id
    if not run.exists():
        topic.init(run_id, "dev", "Open observation", research_route="B", review_policy="light")
    state_path = run / "staged_topic.json"
    with topic.job_lock(run):
        state = topic.load(state_path)
        if state["status"] == "research_exploration":
            state["funnel_screening"] = True
            topic.record_research(run, state, packet)
            topic.write(state_path, state)
        topic.load_research(run, state)
        if topic.digest(packet) != state["research_packet_sha256"]:
            raise ValueError("Literature belongs to a different research packet")
        if winner and state.get("funnel_screening"):
            if state["status"] != "funnel_screened":
                raise ValueError("Complete screening before initial literature promotion")
            topic.verify_light_literature(run, state, "initial")
            initial = run / "initial"
            archive = work / "screening_receipts" / candidate
            archive.mkdir(parents=True, exist_ok=True)
            for name in ("checkpoint.json", "literature_matrix.json", "abstract_collection.json",
                         "theories.json", "language_tracks.json"):
                shutil.copyfile(initial / name, archive / name)
            checkpoint = topic.load(initial / "checkpoint.json")
            state.update(funnel_screening=False, status="initial",
                         funnel_upgrade_sha256=topic.digest(checkpoint),
                         funnel_initial_screened_batches=len(checkpoint["batches"]))
            topic.write(state_path, state)
        checkpoint_path = run / "initial/checkpoint.json"
        if winner and state["status"] == "initial":
            checkpoint = topic.load(checkpoint_path)
            if checkpoint["config"]["target"] == 3:
                topic.search(run, state, "initial", True, screening_upgrade=state["funnel_upgrade_sha256"])
                topic.write(state_path, state)
        if state["status"] == "initial":
            topic.advance(run, state)
            topic.write(state_path, state)
        target_status = "supplemental" if winner else "funnel_screened"
        if state["status"] != target_status:
            return None, state["status"]
        topic.verify_light_literature(run, state, "initial")
        matrix = topic.load(run / "initial/literature_matrix.json")
        expected = topic.POLICY["dev"]["initial"] if winner else 3
        if len(matrix["rows"]) != expected:
            raise ValueError(f"Expected exactly {expected} distinct verified initial literature rows")
        return {"run_id": run_id, "packet": packet, "literature": matrix,
                "theory": topic.load(run / "initial/theories.json"),
                "receipt_sha256": state["initial_receipt_sha256"]}, state["status"]


def open_formal_candidate(record, selection_folder, selector, reason, *, direct=False):
    """Carry verified native receipts into the unchanged formal review gates."""
    source = topic.run_mode.RUNS / record["run_id"]
    state = topic.load(source / "staged_topic.json")
    verified = topic.verify_light_literature(source, state, "initial")
    target_status = "funnel_screened" if direct else "supplemental"
    if verified != record["receipt_sha256"] or state["status"] != target_status:
        raise ValueError("Formal handoff requires the completed initial literature receipt")
    matrix = topic.load(source / "initial/literature_matrix.json")
    tracks = topic.load(source / "initial/language_tracks.json")
    initial_target = topic.FUNNEL_LITERATURE["initial"] if direct else topic.POLICY["formal"]["initial"]
    if (len(matrix["rows"]) != initial_target
            or any(entry["deficit"] for entry in tracks.values())):
        raise ValueError("Formal initial literature standard has not been met")

    run_id = record["run_id"] + "_formal"
    work = topic.VERSION / "runs_candidate" / run_id
    if not work.exists():
        topic.init(run_id, "formal", state["theme"], research_route="B", review_policy="light")
    state_path = work / "staged_topic.json"
    with topic.job_lock(work):
        formal = topic.load(state_path)
        lineage = {"screening_run_id": source.name, "native_initial_receipt": verified,
                   "research_sha256": state["research_packet_sha256"]}
        if "funnel_lineage" in formal:
            if (formal["funnel_lineage"] != lineage
                    or formal.get("funnel_literature") != (topic.FUNNEL_LITERATURE if direct else None)):
                raise ValueError("Formal handoff lineage changed")
            topic.verify_light_literature(work, formal, "initial")
            return run_id, formal["status"]
        if formal["status"] != "research_exploration":
            raise ValueError("Formal candidate namespace is already in use")
        packet = topic.load_research(source, state)
        exchange = packet["exchange"]
        challenge = work / "funnel_critical"
        challenge.mkdir(exist_ok=True)
        receipt = {}
        for label, name in (("events", "events.jsonl"), ("response", "result.json")):
            file = challenge / name
            shutil.copyfile(selection_folder / name, file)
            receipt[label] = file.relative_to(work).as_posix()
            receipt[f"{label}_sha256"] = topic.sha(file)
        exchange.update(critical_actor=selector, critical_receipt=receipt,
                        challenge=exchange["challenge"] + "\n独立横评的反诘与取舍：" + reason)
        manifest_path = work / "run_manifest.json"
        manifest = topic.load(manifest_path)
        for field in ("firsthand_observation", "candidate_screening", "field_selection"):
            formal[field] = manifest[field] = True
        if direct:
            formal["funnel_literature"] = manifest["funnel_literature"] = topic.FUNNEL_LITERATURE
        topic.write(manifest_path, manifest)
        topic.write(state_path, formal)
        topic.record_research(work, formal, packet)
        if direct:
            topic.bind_research_question(work, formal, exchange["academic_question"],
                exchange["candidate_question"], exchange["field_selection"]["selected_field"])
        shutil.copytree(source / "initial", work / "initial", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(".lock"))
        if topic.literature_receipt_hash(work, "initial") != verified:
            raise ValueError("Initial source receipts changed during formal handoff")
        formal.update(status="preliminary_review", initial_sha256=topic.digest(matrix),
                      initial_receipt_sha256=verified, question=formal.get("question_contract", {}).get(
                          "core_question", exchange["candidate_question"]),
                      funnel_lineage=lineage)
        topic.write(state_path, formal)
        return run_id, formal["status"]



def run_funnel(work, *, seed=None):
    profile = work / "funnel_profile.json"
    if not profile.exists():
        legacy_run = (work / "round_01").exists()
        topic.write(profile, {"profile": "legacy" if legacy_run else "china_value_3_plus_30"})
    profile_name = topic.load(profile)["profile"]
    if profile_name not in {"legacy", "china_value_3_plus_30"}:
        raise ValueError("Unknown funnel profile")
    direct = profile_name == "china_value_3_plus_30"
    shortlist_size = 2 if direct else SHORTLIST
    collected = {}
    if seed:
        seed = seed.resolve()
        if not (work / "seed").exists():
            (work / "seed").mkdir()
        # Record exactly the existing raw response and call log.
        for name in ("observation.json", "observation_events.jsonl"):
            destination = work / "seed" / name
            if not destination.exists():
                shutil.copyfile(seed / name, destination)
        _, trace = completed_actor(work / "seed/observation_events.jsonl", web_allowed=True)
        collected = inventory(read_materials(topic.load(work / "seed/observation.json"), trace))
    elif (work / "seed").exists():
        _, trace = completed_actor(work / "seed/observation_events.jsonl", web_allowed=True)
        collected = inventory(read_materials(topic.load(work / "seed/observation.json"), trace))
    result = {"status": "exploration_incomplete"}
    for index in range(1, EXPLORATION_ROUNDS + 1):
        folder = work / f"round_{index:02}"
        if not breadth(collected) or index > 1 or (folder / "observe").exists():
            observed, _, trace = invoke_stage(folder / "observe", CHINA_OBSERVE if direct else OBSERVE, collected, web_allowed=True)
            additions = [dict(row, id=f"{index}-{row['id']}") for row in read_materials(observed, trace)]
            collected = inventory([*collected.values(), *additions])
        topic.write(folder / "inventory.json", collected)
        topic.write(work / "status.json", {"status": "observed", "round": index,
                    "materials": len(collected), "domains": sorted({row["domain"] for row in collected.values()})})
        if not breadth(collected):
            continue
        generated, author, _ = invoke_stage(folder / "generate", CANDIDATES, {
            "materials": collected, "contract": topic.FIELD_SELECTION_INSTRUCTION,
            "packet_contract": (
                "packet={reality,event_packet,exchange,issue_plan}. reality={phenomenon,search_focus,sources}; "
                "sources kind=firsthand_account,material_id,url,locator,context,action,result,supports,limits. "
                "event_packet={sources (source_id to URL),events [{identity,material_id,facts [{source_id,statement,use,key,status}]}],sensitivity}; "
                "status=single_account/corroborated/unverified/contradicted/inference. "
                "exchange={expectation,observation,initial_explanation,challenge,candidate_question,academic_question,"
                "search_focus,empirical_comparison,field_selection,candidate_screening}. candidate_screening="
                "{comparison_reason,selected_question,candidates [{question,academic_question,event_ids,common_basis,"
                "mechanism,explanatory_value,decision_reason,empirical_puzzle,design}]}; compare at least two distinct questions. "
                "issue_plan={issue,why,object_search,issue_search,theory_search}."
            )})
        try:
            candidates = candidate_packets(generated, collected, author)
        except (ValueError, KeyError, TypeError) as exc:
            result = {"status": "candidate_validation_failed", "reason": str(exc)}
            topic.write(folder / "candidate_error.json", result)
            continue
        bound = {key: {"packet": packet} for key, packet in candidates.items()}
        topic.write(folder / "eligible_candidates.json", bound)
        topic.write(work / "status.json", {"status": "horizontal_review", "round": index,
                    "materials": len(collected), "candidates": len(bound)})
        prescreen = None
        comparison_input = bound
        distinct_actors = {author}
        if direct:
            prescreen, screener, _ = invoke_stage(folder / "screen_five", FIRST_SCREEN, bound)
            if screener == author:
                raise ValueError("Initial screen must be independently assessed")
            distinct_actors.add(screener)
            five = ranked(prescreen, bound, maximum=5)
            if len(five) != 5:
                result = {"status": "first_screen_below_quality_threshold", "shortlist": five}
                continue
            comparison_input = {key: bound[key] for key in five}
        review, reviewer, _ = invoke_stage(
            folder / "compare", SECOND_SCREEN if direct else COMPARE, comparison_input)
        if reviewer in distinct_actors:
            raise ValueError("Horizontal reviewer must be independent")
        shortlist = ranked(review, comparison_input, maximum=shortlist_size)
        if len(shortlist) != shortlist_size:
            result = {"status": "shortlist_below_quality_threshold", "shortlist": shortlist}
            continue
        reports_path = folder / "shortlist_research.json"
        if reports_path.exists():
            reports = topic.load(reports_path)
            if set(reports) != set(shortlist) or any(
                    reports[key]["packet"] != candidates[key] for key in shortlist):
                raise ValueError("Archived shortlist no longer matches the horizontal comparison")
        else:
            topic.write(work / "status.json", {"status": "screening_literature", "shortlist": shortlist})
            results = {}
            with ThreadPoolExecutor(max_workers=shortlist_size) as worker:
                for key in shortlist:
                    results[key] = worker.submit(stage_literature, work, key, candidates[key],
                                                 round_number=index if direct else None)
            reports = {}
            pending = {}
            for key, job in results.items():
                record, status = job.result()
                if record is None:
                    pending[key] = status
                else:
                    reports[key] = record
            if pending:
                return {"status": "screening_literature_pending", "candidates": pending}
            topic.write(reports_path, reports)
        decision, selector, _ = invoke_stage(folder / "select", SELECT_TWO if direct else SELECT, reports)
        if selector in distinct_actors | {reviewer}:
            raise ValueError("Final comparative reviewer must be independent")
        winners = ranked(decision, reports, maximum=1)
        if direct and not winners:
            result = {"status": "no_winner_after_literature", "shortlist": shortlist}
            continue
        if len(winners) != 1:
            raise ValueError("The independent comparison must select one winner")
        winner = winners[0]
        topic.write(work / "alternates.json", {key: {
            "packet": packet, "horizontal_review": next(
                (row for row in review["decisions"] if row["id"] == key), None),
            "first_screen": next((row for row in (prescreen or {}).get("decisions", [])
                                  if row["id"] == key), None),
            "literature": reports.get(key), "final_review": next(
                (row for row in decision["decisions"] if row["id"] == key), None),
        } for key, packet in candidates.items() if key != winner})
        topic.write(work / "winner.json", {"id": winner, "run_id": reports[winner]["run_id"],
                    "three_paper_receipt": reports[winner]["receipt_sha256"], "decision": decision})
        if direct:
            record, status = reports[winner], "funnel_screened"
        else:
            record, status = stage_literature(work, winner, candidates[winner], winner=True)
        if not record:
            return {"status": "winner_initial_pending", "winner": winner,
                    "run_id": reports[winner]["run_id"], "run_status": status}
        reason = next(row["reason"] for row in decision["decisions"] if row["id"] == winner)
        formal_id, formal_status = open_formal_candidate(record, folder / "select", selector, reason, direct=direct)
        return {"status": "original_workflow_ready", "winner": winner, "run_id": formal_id,
                "run_status": formal_status, "screening_run_id": record["run_id"]}
    return {**result, "materials": len(collected)}


def main(args):
    from topic_selection import PROFILE, run_web
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--seed", type=Path, help="Import native observation response and raw call log")
    parser.add_argument("--case-source", choices=("web", "local"))
    parser.add_argument("--discipline", help="Research discipline (default: 社会学)")
    parser.add_argument("--material", action="append", type=Path, default=[],
                        help="Original file or dedicated directory of original materials")
    parser.add_argument("--material-index", type=Path)
    parser.add_argument("--theme")
    options = parser.parse_args(args)
    run_id = options.run_id
    if not (run_id.isascii() and run_id.isalnum() and 1 <= len(run_id) <= 32):
        parser.error("Use an alphanumeric funnel ID, up to 32 characters")
    work = topic.VERSION / "runs_funnel" / run_id
    work.mkdir(parents=True, exist_ok=True)
    with topic.job_lock(work):
        manifest_path = work / "run_manifest.json"
        historical = not manifest_path.exists() and any((work / name).exists() for name in (
            "funnel_profile.json", "round_01", "local_sources.json"))
        if historical:
            if any((options.case_source, options.discipline, options.seed, options.material,
                    options.material_index, options.theme)):
                parser.error("Historical run: use its run ID alone, or use a fresh run ID.")
            if (work / "status.json").exists():
                result = topic.load(work / "status.json")
            elif (work / "winner.json").exists():
                result = topic.load(work / "winner.json")
            else:
                result = {"status": "historical_checkpoint", "run_id": run_id}
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return
        saved = topic.load(manifest_path) if manifest_path.exists() else None
        if saved and saved.get("profile") != PROFILE:
            if any((options.case_source, options.discipline, options.seed, options.material,
                    options.material_index, options.theme)):
                parser.error("Historical selection run: use its run ID alone, or use a fresh run ID.")
            result = topic.load(work / "status.json") if (work / "status.json").exists() else saved
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return
        source = options.case_source or (saved["case_source"] if saved else "web")
        discipline = (options.discipline if options.discipline is not None
                      else saved["discipline"] if saved else "社会学").strip()
        if not discipline or any(ord(c) < 32 for c in discipline) or len(discipline) > 80:
            parser.error("Use a nonempty discipline name.")
        config = {"profile": PROFILE, "run_id": run_id, "case_source": source,
                  "discipline": discipline, "candidate_count": 2 if source == "local" else 3,
                  "initial_per_candidate": 3, "initial_tracks": {"zh": 2, "en": 1},
                  "formal_literature": topic.FUNNEL_LITERATURE,
                  "theme": options.theme if options.theme is not None else saved["theme"] if saved else None}
        if saved and saved != config:
            parser.error("Run configuration changed. Use a fresh run ID.")
        if source == "local":
            if options.seed or options.case_source == "web" or (work / "funnel_profile.json").exists():
                parser.error("A run cannot mix local and web case sources.")
            from local_case_source import register, run_selection
            materials = register(work, options.material, options.material_index,
                                 options.theme if (work / "local_sources.json").exists() else config["theme"])
            if not saved:
                topic.write(manifest_path, config)
            result = run_selection(work, materials, config)
        else:
            if options.material or options.material_index or options.theme:
                parser.error("Use --case-source local to specify field material.")
            if not saved:
                topic.write(manifest_path, config)
            result = run_web(work, config, seed=options.seed)
        topic.write(work / "status.json", result)
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    raise SystemExit("Use socioweave.py topic funnel")
