"""Run a ChatGPT-authenticated Codex search and admit only traceable observations."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from abstract_acquisition import abstract_text, clean_doi, job_lock, safe_url, text_hash
from call_usage import TokenBudgetPaused, enforce as enforce_token_budget, meter
from collect_common import digest, load, normalize, now, sha, write
from verified_identity import MATCH, resolve


ENGINE = "codex_native_v1"


def web_url(url):
    if not safe_url(url):
        # Source references may point to an abstract on the first page of a publisher PDF.
        if not isinstance(url, str):
            return None
        try:
            parsed = urlsplit(url)
        except ValueError:
            return None
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username
                or not parsed.path.lower().endswith(".pdf")):
            return None
    parsed = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
             if not key.lower().startswith("utm_")]
    return urlunsplit((parsed.scheme, parsed.netloc.lower(), parsed.path.rstrip("/") or "/",
                       urlencode(sorted(query)), ""))


def evidence(path):
    trace = []
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            event = json.loads(line)
            item = event.get("item") or {}
            if event["type"] == "item.completed" and item.get("type") == "web_search":
                trace.append(item)
            if event["type"] == "item.completed" and item.get("type") in (
                "command_execution", "mcp_tool_call", "file_change",
            ):
                raise ValueError("Non-native execution in literature search session")
    return trace


def _same_publisher_doi(url):
    if not url:
        return None
    address = urlsplit(url)
    match = re.fullmatch(r"/doi/(?:(?:abs|full|pdf)/)?(10\.\d{4,9}/\S+)", address.path)
    return (address.hostname, match[1].casefold()) if match else None


def proof(url, event_id, trace):
    canonical = web_url(url)
    doi_key = _same_publisher_doi(canonical)
    for event in trace:
        if not canonical or event["id"] != event_id:
            continue
        if any(
            web_url(result.get("url")) == canonical
            or (doi_key and _same_publisher_doi(web_url(result.get("url"))) == doi_key)
            for result in event.get("results", [])
        ):
            return True
        action = event.get("action")
        if isinstance(action, dict) and action.get("type") in ("open_page", "find_in_page"):
            act_url = web_url(action.get("url"))
            if (act_url == canonical or (doi_key and _same_publisher_doi(act_url) == doi_key)) and bool(event.get("results")):
                return True
    return False


def url_event(url, trace):
    # The model sees search references; CLI item ids belong to the outer receipt.
    return next((event["id"] for event in reversed(trace)
                 if proof(url, event["id"], [event])), None)


def observation(row, trace, journals, batch, position, *, external=False):
    if row["journal"] not in journals or not normalize(row["title"]):
        raise ValueError("out_of_scope")
    authors = [name.strip() for name in row["authors"] if isinstance(name, str) and name.strip()]
    if not authors or not 1900 <= row["year"] <= 2100:
        raise ValueError("bibliography_incomplete")
    if row["relevance"] not in ("direct", "substantive") or not row["relevance_reason"].strip():
        raise ValueError("relevance_unconfirmed")
    summary = abstract_text(row["abstract_summary"], row["title"])
    excerpt = row["abstract_excerpt"].strip()
    if not summary or not 8 <= len(excerpt) <= 90 or not row["abstract_locator"].strip():
        raise ValueError("abstract_not_verified")
    identity_event = url_event(row["metadata_url"], trace)
    abstract_event = url_event(row["abstract_url"], trace)
    if not identity_event or not abstract_event:
        raise ValueError("missing_native_tool_receipt")
    if external and not any(event["id"] == abstract_event and excerpt in event["results"][0]["snippet"]
                            for event in trace):
        raise ValueError("Abstract excerpt is absent from the archived snapshot")
    return dict(row, authors=authors, doi=clean_doi(row["doi"]), year=str(row["year"]),
                status="valid_abstract", provider="external_snapshot" if external else "codex_native_web", url=row["abstract_url"],
                abstract_summary=summary, abstract_hash=text_hash(summary),
                excerpt_sha256=text_hash(excerpt), searched_at=now(), batch=batch,
                observation_id=f"{batch}:{position}",
                metadata_event_id=identity_event, abstract_event_id=abstract_event)


EXTERNAL_ENGINE = "external_snapshot_v1"
PRE_ADAPTER_COLLECTOR = "f46fe4d3af92995ef6da50beb4ef758172721e4d6c8bee38dfc4fc097212c15c"


def external_batch(path, archive=None):
    from provider_receipts import contained

    data = load(path)
    if (not isinstance(data, dict) or any(not isinstance(data.get(k), list)
            for k in ("papers", "unverified", "search_notes", "snapshots"))
            or not data["snapshots"] or not all(isinstance(row, dict) for k in ("papers", "unverified", "snapshots")
                                                for row in data[k])
            or not all(isinstance(note, str) for note in data["search_notes"])):
        raise ValueError("Invalid external batch shape")
    trace = []
    seen = set()
    for item in data["snapshots"]:
        url = item["url"]
        parsed = urlsplit(url)
        snapshot = contained(path.parent, item["file"])
        if (parsed.scheme != "https" or parsed.username is not None or not web_url(url)
                or web_url(url) in seen or sha(snapshot) != item["sha256"]):
            raise ValueError("Invalid, duplicate or changed web snapshot")
        seen.add(web_url(url))
        snippet = snapshot.read_text(encoding="utf-8-sig")
        if not snippet.strip():
            raise ValueError("Empty web snapshot")
        if archive is not None:
            destination = archive / snapshot.relative_to(path.parent.resolve())
            if destination == archive / "external_batch.json":
                raise ValueError("Snapshot conflicts with batch manifest")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(snapshot, destination)
        trace.append({"id": digest(item), "results": [{"url": url, "snippet": snippet}]})
    return data, trace


def receive_external(work, journals, *, publish=True):
    from provider_receipts import contained

    state = load(work / "checkpoint.json")
    bundle = load(work / "abstract_collection.json")
    if (bundle["schema_version"] != 2 or bundle["engine"] != EXTERNAL_ENGINE
            or state["engine"] != EXTERNAL_ENGINE or bundle["journals"] != journals
            or state["config"]["journals"] != journals or state["collection_id"] != bundle["collection_id"]
            or state["batches"] != bundle["batches"]):
        raise ValueError("Wrong external abstract collection")
    observations = []
    for batch in bundle["batches"]:
        if batch["status"] != "completed":
            continue
        name = batch["batch"]
        path = contained(work, Path(name) / "external_batch.json")
        if batch["response_sha256"] != sha(path):
            raise ValueError("External batch manifest changed")
        data, trace = external_batch(path)
        track = batch.get("track")
        batch_journals = state["config"]["tracks"][track]["journals"] if track else journals
        for position, row in enumerate(data["papers"], 1):
            try:
                restored = observation(row, trace, batch_journals, name, position, external=True)
            except (ValueError, KeyError, TypeError):
                continue
            observations.append(dict(restored, searched_at=batch["finished_at"]))
    papers, conflicts = group(observations)
    if (observations != state["observations"] or papers != bundle["articles"]
            or conflicts != bundle["conflicts"] or len(papers) != bundle["count"]):
        raise ValueError("External observations or identity groups changed")
    rows = [dict(paper, evidence_id="E_" + digest([paper["article_id"], paper["abstract_hash"]])[:24],
                 excerpt_visible_in_logged_result=True, analysis_status="not_analyzed") for paper in papers]
    matrix = dict(schema_version=2, mode="abstract_only", engine=EXTERNAL_ENGINE,
                  collection_id=bundle["collection_id"], collection_sha256=digest(bundle),
                  theme=bundle["theme"], journals=journals, verified_rows=len(rows),
                  excerpt_visible_count=len(rows), rows=rows, conflicts=conflicts)
    if bundle.get("run_mode") == "dev":
        matrix.update(run_mode="dev", formal_eligible=False, workload_sha256=bundle["workload_sha256"])
    if publish:
        write(work / "literature_matrix.json", matrix)
    return matrix


def group(rows):
    """Apply the existing identity rule across all observations, including the seventh journal."""
    components = []
    problems = []
    for row in rows:
        linked = []
        for component in components:
            for prev in component:
                same_doi = row["doi"] and row["doi"] == prev["doi"]
                same_title = (row["journal"] == prev["journal"]
                              and normalize(row["title"]) == normalize(prev["title"]))
                if same_doi or same_title and row["year"] == prev["year"]:
                    decision = resolve(prev, row)
                    if decision in MATCH:
                        linked.append(component)
                    elif same_doi or decision == "doi_conflict":
                        problems.append({"ids": [prev["observation_id"], row["observation_id"]],
                                         "reason": decision})
            # Compare each member; a lone author cannot bridge incompatible teams.
        merged = [row]
        for component in linked:
            if component in components:
                components.remove(component)
                merged.extend(component)
        components.append(merged)
    bad = {ident for conflict in problems for ident in conflict["ids"]}
    papers = []
    for component in components:
        conflicts = [resolve(a, b) for pos, a in enumerate(component) for b in component[pos + 1:]
                     if resolve(a, b) not in MATCH]
        if conflicts:
            problems.append({"ids": [r["observation_id"] for r in component],
                             "reason": "ambiguous_bridge:" + conflicts[0]})
        if conflicts or any(r["observation_id"] in bad for r in component):
            continue
        r = max(component, key=lambda item: (len(item["authors"]), item["relevance"] == "direct"))
        ident = r["doi"] or [r["journal"], normalize(r["title"]), r["year"],
                            sorted(normalize(n) for n in r["authors"])]
        papers.append(dict(r, article_id="A_" + digest(ident)[:24], provenance=component))
    return papers, problems


LEGACY_LOGIN_SOURCE = "4ceaa8c84aefb9468d66b623cbd93567c4fa2361139e6dcdb7c495584b6b7173"
UNCHANGED_COLLECTOR_CONTRACT = "d61e400a004e67c579eb1868fda0d59a2b9dd605c33b161ed9553514bfbd12c2"
LEGACY_LOGIN_FAILURE = "Codex CLI needs the existing ChatGPT login"


def cli_environment():
    env = {k: v for k, v in os.environ.items()
           if not (k.upper().endswith("_API_KEY") or k.startswith("CODEX_APP_TOOLS_")
                   or k in {"CODEX_SANDBOX_NETWORK_DISABLED", "CODEX_THREAD_ID", "CODEX_SESSION_ID"})}
    # The Windows desktop child can inherit USERPROFILE while the CLI's OS home lookup fails.
    if not env.get("CODEX_HOME") and os.name == "nt" and env.get("USERPROFILE"):
        existing = Path(env["USERPROFILE"]) / ".codex"
        if existing.is_dir():
            env["CODEX_HOME"] = str(existing)
    return env


def cli_executable():
    executable = shutil.which("codex")
    if executable:
        return executable
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        folder = Path(os.environ["LOCALAPPDATA"]) / "OpenAI/Codex/bin"
        installed = sorted(folder.glob("*/codex.exe"), key=lambda p: p.stat().st_mtime, reverse=True)
        if installed:
            return str(installed[0])
    raise RuntimeError("Codex CLI not found")


def login_probe(executable, env):
    login = subprocess.run([executable, "login", "status"], capture_output=True,
                           env=env, timeout=20, encoding="utf-8", errors="replace")
    def sanitize(output):
        output = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", output)
        for variable in ("USERPROFILE", "CODEX_HOME"):
            path = env.get(variable)
            if path:
                output = re.sub(re.escape(path.replace("\\", "\\\\")), "<user-dir>", output, flags=re.I)
                output = re.sub(re.escape(path), "<user-dir>", output, flags=re.I)
        return re.sub(r"(?i)(?:\bBearer\s+|\bsk-)[A-Za-z0-9_.-]+", "<redacted>", output)

    stdout, stderr = sanitize(login.stdout), sanitize(login.stderr)
    chatgpt = login.returncode == 0 and any(
        re.fullmatch(r"\s*logged\s+in\s+using\s+chatgpt\s*\.?\s*", line, re.I)
        for line in (stdout + "\n" + stderr).splitlines()
    )
    return {"chatgpt": chatgpt, "exit_code": login.returncode, "stdout": stdout, "stderr": stderr}


def invoke(executable, work, prompt, schema, *, timeout, model=None, purpose='literature_search', web=True):
    """Use the existing ChatGPT login without passing API keys."""
    enforce_token_budget(work)
    for filename in ("prompt.txt", "events.jsonl", "stderr.log", "response.json"):
        if (work / filename).exists():
            raise FileExistsError("Batch already exists")
    (work / "prompt.txt").write_text(prompt, encoding="utf-8")
    env = cli_environment()
    login = login_probe(executable, env)
    write(work / "login_diagnostics.json", login)
    write(work / "login_status.json", {"chatgpt": login["chatgpt"]})
    if not login["chatgpt"]:
        raise RuntimeError(f"{LEGACY_LOGIN_FAILURE} (exit {login['exit_code']}; see login_diagnostics.json)")
    command = [
        executable, "-a", "never", *(["--search"] if web else []), "exec", "--ignore-user-config",
        "-s", "read-only", "--ephemeral", "--skip-git-repo-check", "-C", str(work),
        "--json", "--output-schema", str(schema.resolve()), "-o", str(work / "response.json"),
    ]
    if not web:
        command.extend(["-c", 'web_search="disabled"'])
    if model:
        command.extend(["-m", model])
    payload = prompt.encode("utf-8")
    with meter(work, purpose=purpose, model=model, payload=payload) as usage:
        with (work / "events.jsonl").open("wb") as events, (work / "stderr.log").open("wb") as errors:
            code = subprocess.run(command + ["-"], input=payload, stdout=events, stderr=errors,
                                  env=env, timeout=timeout).returncode
        usage["returncode"] = code
        return code


def track_counts(config, observations, prior=()):
    """Count unique verified additions separately for each journal track."""
    before, _ = group(prior)
    scoped = [dict(row, observation_id="supplemental:" + row["observation_id"])
              for row in observations] if prior else observations
    combined, _ = group([*prior, *scoped])
    counts = {}
    for key, track in config.get("tracks", {}).items():
        journals = track["journals"]
        submitted = sum(row["journal"] in journals for row in observations)
        added = sum(row["journal"] in journals for row in combined) - sum(
            row["journal"] in journals for row in before)
        counts[key] = {"target": track["target"], "verified_observations": submitted,
                       "unique_added": added, "deduplicated_or_conflicting": submitted - added,
                       "deficit": max(0, track["target"] - added)}
    return counts


BASELINE_COLLECTOR = "eaca7569c4a65152659bf817121b723895a5f3714c9e37b58dde46127f739842"


def next_track(counts, batches):
    missing = [key for key, summary in counts.items() if summary["deficit"]]
    return min(missing, key=lambda key: sum(entry.get("track") == key for entry in batches), default=None)


def collect(config, work, template, schema, *, resume=False, pilot=None, budget_migration=None,
            initial_observations=(), external=None, screening_upgrade=None):
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    phase = config.get("topic_search_phase")
    if phase == "initial":
        targets = (3, 5) if config.get("run_mode") == "dev" or config.get("funnel_literature") == "3+30" else (5,)
    elif phase == "supplemental":
        if config.get("run_mode") == "dev":
            targets = (5,)
        else:
            targets = (30,) if config.get("funnel_literature") == "3+30" else (35,)
    else:
        targets = (10,) if config.get("run_mode") == "dev" else (20, 100)
    if config["target"] not in targets or not 2 <= len(config["theme"].strip()) <= 160:
        raise ValueError("Invalid theme or target")
    if not 1 <= config["max_batches"] <= 8 or not 60 <= config["timeout_seconds"] <= 1800:
        raise ValueError("Invalid execution budget")
    action_limit = config.get("native_actions_per_batch")
    if action_limit is not None and (type(action_limit) is not int or not 1 <= action_limit <= 10):
        raise ValueError("Invalid native web action budget")
    engine = ENGINE if external is None else EXTERNAL_ENGINE
    identity = digest([engine, config, sha(template), sha(schema), sha(__file__)])
    with job_lock(work):
        checkpoint = work / "checkpoint.json"
        if checkpoint.exists() != resume:
            raise ValueError("Choose an unused work path or use --resume")
        state = load(checkpoint) if resume else dict(
            config_sha256=identity, collection_id="COL_" + digest([identity, str(work), now()])[:24],
            engine=engine, config=config, batches=[], observations=[], rejected=[],
        )
        if state["engine"] != engine:
            raise ValueError("Resume with the original collection engine")
        if resume and external is not None:
            receive_external(work, config["journals"], publish=False)
        if resume and external is None and state["config_sha256"] == digest(
                [ENGINE, config, sha(template), sha(schema), PRE_ADAPTER_COLLECTOR]):
            state["config_sha256"] = identity
        if resume and not config.get("tracks") and state["config"] == config:
            previous = digest([engine, config, sha(template), sha(schema), BASELINE_COLLECTOR])
            if state["config_sha256"] == previous:
                state["previous_config_sha256"] = previous
                state["config_sha256"] = identity
        if resume and not config.get("topic_batch_budget") and state["config"] == config:
            previous = digest([ENGINE, config, sha(template), sha(schema), UNCHANGED_COLLECTOR_CONTRACT])
            if state["config_sha256"] == previous:
                state["previous_config_sha256"] = previous
                state["config_sha256"] = identity
        prior_code = "1414f772c0e91b0e3f5d40c9d23f1017821be1961e1dab3ed3307fad396a2a32"
        if resume and state["config_sha256"] in {
                digest([engine, config, sha(template), sha(schema), code])
                for code in ("946a40bd5ca6f279a998ae31f0d729ebb2b195bbefe775e743cacdf675b8af24", prior_code, "cd7875dcef59c9b76bfc1c0d246c6540a744203d5d4c10b2001524e75f49e076", "8c95fd3faaf6c2de904e11dfdd80878d0f61139d94fe0697aa2758f11ee2a3ee", "58d7e798de99a5a62a2720805d37f14867a34b8da7db3d875c888e19ef4e2107")}:
            state["previous_config_sha256"] = state["config_sha256"]
            state["config_sha256"] = identity
        if state["config_sha256"] != identity and screening_upgrade is not None:
            old = state["config"]
            counts = track_counts(old, state["observations"])
            if (not resume or phase != "initial" or old.get("run_mode") != "dev"
                    or old["target"] != 3 or config["target"] != 5
                    or digest(state) != screening_upgrade
                    or dict(old, target=5, tracks=config["tracks"],
                            max_batches=old["max_batches"] + len(state["batches"])) != config
                    or [old["tracks"][key]["target"] for key in ("zh", "en")] != [2, 1]
                    or any(entry["deficit"] for entry in counts.values())):
                raise ValueError("Only the verified three-paper screening checkpoint can be promoted")
            state["screening_upgrade"] = {
                "checkpoint_sha256": screening_upgrade, "prior_config_sha256": state["config_sha256"],
                "changed_at": now(),
            }
            state.update(config=config, config_sha256=identity)
            write(checkpoint, state)
        if state["config_sha256"] != identity and budget_migration is not None:
            old = state["config"]
            migrated = dict(old, max_batches=config["max_batches"], topic_batch_budget=config["topic_batch_budget"])
            if (not resume or phase not in {"initial", "supplemental"} or old.get("run_mode") != "dev"
                    or digest(state) != budget_migration or migrated != config
                    or old["max_batches"] >= config["max_batches"]):
                raise ValueError("Checkpoint does not qualify for the reviewed budget increase")
            state.setdefault("budget_history", []).append({
                "prior_config": old, "prior_config_sha256": state["config_sha256"],
                "prior_checkpoint_sha256": budget_migration, "changed_at": now()})
            state.update(config=config, config_sha256=identity)
            write(checkpoint, state)
        if state["config_sha256"] != identity:
            legacy_identity = digest([ENGINE, config, sha(template), sha(schema), LEGACY_LOGIN_SOURCE])
            if (state["config_sha256"] != legacy_identity or state["config"] != config
                    or state["observations"] or state["rejected"] or not state["batches"]
                    or not all(batch["status"] == "failed" and batch["failure"] == LEGACY_LOGIN_FAILURE
                               and load(work / batch["batch"] / "login_status.json") == {"chatgpt": False}
                               and not (work / batch["batch"] / "events.jsonl").exists()
                               for batch in state["batches"])):
                raise ValueError("Resume requires the original config and code")
            state["previous_config_sha256"] = state["config_sha256"]
            state["config_sha256"] = identity
            state["login_preflight_only_batches"] = [batch["batch"] for batch in state["batches"]]
        if external is not None and pilot:
            raise ValueError("External batches cannot import a native pilot")
        if not resume and pilot:
            pilot_dir, review = pilot
            original = load(pilot_dir / "checkpoint.json")
            accepted = set(review["article_ids"])
            selected = [p for p in load(pilot_dir / "abstract_collection.json")["articles"]
                        if p["article_id"] in accepted]
            ids = {r["observation_id"] for p in selected for r in p["provenance"]}
            state["observations"] = [r for r in original["observations"] if r["observation_id"] in ids]
            state["batches"] = [r for r in original["batches"] if r["status"] == "completed"]
            state["pilot_review_sha256"] = digest(review)
            for batch in state["batches"]:
                name = batch["batch"]
                shutil.copytree(pilot_dir / name, work / name)
        write(checkpoint, state)
        executable = cli_executable() if external is None else None
        for _ in range(1 if external is not None or config.get("topic_batch_budget") else config["max_batches"]):
            papers, _ = group(state["observations"])
            effective_count = len(papers)
            if initial_observations:
                prior, _ = group(initial_observations)
                scoped = [dict(row, observation_id="supplemental:" + row["observation_id"])
                          for row in state["observations"]]
                combined, _ = group([*initial_observations, *scoped])
                effective_count = len(combined) - len(prior)
            counts = track_counts(config, state["observations"], initial_observations)
            track = next_track(counts, state["batches"])
            if counts and not track:
                if external is None or config.get("topic_search_phase") != "initial":
                    break
                track = "zh"  # A final source-backed theory note can still be supplied.
            batch_journals = config["tracks"][track]["journals"] if track else config["journals"]
            if not counts and effective_count >= config["target"] and external is None:
                break
            if len(state["batches"]) - len(state.get("login_preflight_only_batches", [])) >= config["max_batches"]:
                break
            if action_limit and state["batches"] and state["batches"][-1].get("pause_reason"):
                break
            try:
                enforce_token_budget(work / "pending")
            except TokenBudgetPaused as exc:
                state["token_pause"] = str(exc)
                write(checkpoint, state)
                break
            state.pop("token_pause", None)
            prior_numbers = [int(row["batch"].removeprefix("batch_")) for row in state["batches"]]
            batch = f"batch_{max(prior_numbers, default=0) + 1:03}"
            directory = work / batch
            directory.mkdir()
            entry = {"batch": batch, "started_at": now(), "status": "started", "model": config.get("model")}
            if track:
                entry["track"] = track
            state["batches"].append(entry)
            write(checkpoint, state)
            prompt = template.read_text(encoding="utf-8").format(
                theme=config["theme"], journals="、".join(batch_journals),
                desired=min(config.get("papers_per_batch", 24), (counts[track]["deficit"] if track else config["target"] - effective_count)
                            + (0 if config.get("search_guidance") else 3)),
                accepted=json.dumps([*config.get("excluded_titles", []),
                                     *(r["title"] for r in papers)], ensure_ascii=False),
            )
            if config.get("run_mode") == "dev":
                prompt += (f"\n本轮是实验。最多使用 {config['search_action_budget']} 个原生网页工具动作，"
                           "接近预算时先提交已核实条目，保留缺口。")
            if action_limit:
                prompt += (f"\n本批最多执行 {action_limit} 个网页动作。优先保存已核实结果，"
                           "停止时如实记录缺额。")
            guidance = config.get("search_guidance")
            if guidance:
                prompt += "\n三层定位：" + json.dumps(guidance, ensure_ascii=False)
                prompt += ("\n议题层优先，寻找异场域但能解释相同机制的论文；对象层比较近邻避免重复。"
                           "理论层的经典单列。对每篇在摘要转述区分作者命题与研究者推论，"
                           "在相关性理由说明该解释能否回应反诘、能够迁移的条件和解释不到的部分。"
                           "在检索备注记下每层实际查询及结果。"
                           "尽早打开少量优先候选的摘要，再扩大候选名单。"
                           "优先打开免登录摘要页（中文七刊允许打开期刊官网公开 PDF 首页核对摘要），避免打开英文长全文页（如 /doi/full/）或重复打开同一链接；"
                           "必须在预算内实际打开目标篇数对应的摘要页完成核验，不要只停留在搜索结果。abstract_excerpt 严格控制在 8–80 字符内（英文短语切勿超过 85 字符），核验达标即止。"
                           "出版商页面跳转到摘要镜像时，保留本次确实打开且返回该摘要的出版商入口作为摘要网址，"
                           "说明跳转和最终卷期；若入口没有返回可核实摘要，标为未核实。不要提交仅在答复中出现的镜像网址。"
                           "检索词和打开动作均记成本，分别报告发现、核实题录和获得摘要的数量。")
            entry["request_bytes"] = len(prompt.encode("utf-8"))
            write(checkpoint, state)
            try:
                if external is not None:
                    source = Path(external).resolve()
                    shutil.copyfile(source, directory / "external_batch.json")
                    external_batch(source, directory)
                    data, trace = external_batch(directory / "external_batch.json")
                    response_path = directory / "external_batch.json"
                    if any(b.get("response_sha256") == sha(response_path) for b in state["batches"]):
                        raise ValueError("External batch already ingested")
                else:
                    code = invoke(executable, directory, prompt, schema,
                                  timeout=config["timeout_seconds"], model=config.get("model"))
                    if code:
                        raise RuntimeError(f"Codex process exit {code}")
                    trace = evidence(directory / "events.jsonl")
                    if not trace:
                        raise ValueError("No native web_search events")
                    data = load(directory / "response.json")
                    response_path = directory / "response.json"
            except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.TimeoutExpired) as exc:
                entry.update(status="failed", failure=str(exc), finished_at=now())
                write(checkpoint, state)
                break
            finished_at = now()
            for position, row in enumerate(data["papers"], 1):
                try:
                    item = observation(row, trace, batch_journals, batch, position,
                                       external=external is not None)
                    state["observations"].append(item if external is None else dict(item, searched_at=finished_at))
                except (ValueError, KeyError, TypeError) as exc:
                    state["rejected"].append({"title": row.get("title"), "reason": str(exc), "batch": batch})
            state["rejected"].extend(dict(row, batch=batch) for row in data["unverified"])
            entry.update(status="completed", search_events=len(trace),
                         finished_at=now() if external is None else finished_at,
                         response_sha256=sha(response_path), notes=data["search_notes"])
            if external is None:
                events_path = directory / "events.jsonl"
                entry["event_sha256"] = sha(events_path)
                for line in events_path.read_text(encoding="utf-8-sig").splitlines():
                    event = json.loads(line)
                    if event["type"] == "thread.started":
                        entry["invocation_id"] = event["thread_id"]
                    elif event["type"] == "turn.completed":
                        entry["usage"] = event.get("usage")
            if action_limit:
                scoped = [dict(row, observation_id="supplemental:" + row["observation_id"])
                          for row in state["observations"]]
                current, _ = group([*initial_observations, *scoped])
                initial_count = len(prior) if initial_observations else 0
                entry["new_papers"] = len(current) - initial_count - effective_count
                if len(trace) > action_limit:
                    entry.update(budget_exceeded=True, pause_reason="web_budget_exceeded")
                else:
                    same_track = [b for b in state["batches"][:-1] if b.get("track") == track and b.get("status") == "completed"]
                    if same_track and entry["new_papers"] <= 0 and same_track[-1].get("new_papers") == 0:
                        entry["pause_reason"] = "search_strategy_review_required"
            write(checkpoint, state)
            if entry.get("pause_reason"):
                break
        papers, conflicts = group(state["observations"])
        bundle = {
            "engine": engine, "schema_version": 2, "acquisition_mode": "abstract_only",
            "collection_id": state["collection_id"], "theme": config["theme"], "journals": config["journals"],
            "target": config["target"], "count": len(papers), "articles": papers, "conflicts": conflicts,
            "batches": state["batches"], "unverified": state["rejected"],
            "status": "verification_pending" if len(papers) >= config["target"] else "incomplete",
        }
        if config.get("run_mode") == "dev":
            bundle.update(run_mode="dev", formal_eligible=False,
                          workload_sha256=config["workload_sha256"])
            used = (max((b.get("search_events", 0) for b in state["batches"]), default=0)
                    if config.get("topic_batch_budget") else
                    sum(b.get("search_events", 0) for b in state["batches"]))
            if used > config["search_action_budget"]:
                bundle["status"] = "experimental_budget_exceeded"
        if action_limit and state["batches"] and state["batches"][-1].get("pause_reason"):
            bundle["status"] = state["batches"][-1]["pause_reason"]
        if state.get("token_pause"):
            bundle["status"] = "token_budget_paused"
        write(work / "abstract_collection.json", bundle)
        return bundle
