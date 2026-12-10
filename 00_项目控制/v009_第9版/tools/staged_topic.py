"""Two-stage evidence search and failure routing for the v3.2 candidate."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
VERSION = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "00_项目控制"
sys.path[:0] = [str(CONTROL / "v007_第7版/tools"),
                str(CONTROL / "v008_第8版/tools"),
                str(ROOT / "04_议题文献与现实/v012_第12版/tools"),
                str(ROOT / "06_数据方法与分析/v005_第5版/tools")]
from native_library import registry
import run_mode
from topic32 import TASKS, check as check_topic_reasoning

REGISTRY = registry()
from abstract_acquisition import job_lock
from codex_literature import (EXTERNAL_ENGINE, collect, evidence, external_batch, group,
                              next_track, receive_external, track_counts, url_event)
from provider_receipts import contained, external_receipt
from collect_common import digest, load, normalize, sha, write
from native_receiving import receive
from method_paths import PATHS, select_method, verify_material_review
from event_protocol import (FIRSTHAND_OBSERVATION, OBSERVATION, PUBLIC_EVENT_SOURCES,
                            compare_events, firsthand_events, validate_exchange)

POLICY = load(VERSION / "search_policy.json")
SCHEMA = ROOT / REGISTRY["modules"]["04"] / "templates/native_response.schema.json"
LIBRARY = ROOT / "潜在研究选题库.md"
ACADEMIC = {"concept": "S02", "value": "S03", "depth": "S06", "increment": "S05"}
REALITY_TASK = PUBLIC_EVENT_SOURCES + (
    "先用原生网页搜索观察日常社会生活。从新闻、公开讨论、采访、调查或文化现象比较线索；"
    "官方统计与政策用于核实，不以政策目标代替事实。标明个案、舆论、调查及可推广范围，"
    "提炼待解释的矛盾，再把探索线索交给学术初查。"
)
RESEARCH_TASK = (
    "从多个独立真实行动事件出发，比较共同条件、行动过程和结果差异，先明确有依据的预期，再提出研究问题。"
    "用一个概念准确的问句提出核心问题。把研究情境、机制、假设或命题、实证设计分别陈述。"
    "从文献解释与理论反诘推导预期，说明作用条件、竞争解释、支持证据和反证。"
    "描述性或探索性研究可用命题或子问题。独立审查应核对现实来源、社会矛盾、问题单一性、"
    "推导是否成立、各项预期是否回答核心问题、数据是否实际可检验。"
)


def archive(case, library=LIBRARY):
    fields = {
        "core": "核心学术问题", "question": "具体研究问题", "value": "理论价值",
        "literature": "主要文献依据", "missing": "缺少数据", "access": "未来获取方式",
        "run": "运行编号", "review": "审查结论",
    }
    if any(not isinstance(case.get(key), str) or not case[key].strip() for key in fields):
        raise ValueError("Potential topic records require all archive fields")
    key = hashlib.sha256((normalize(case["core"]) + "|" + normalize(case["question"])).encode()).hexdigest()[:20]
    with job_lock(library.parent):
        current = library.read_text(encoding="utf-8") if library.exists() else "# 潜在研究选题库\n"
        marker = f"<!-- topic:{key} -->"
        if marker in current:
            return key
        section = [f"## {case['question']}", marker, ""]
        section.extend(f"- **{label}** {case[name]}" for name, label in fields.items())
        pending = library.with_suffix(".tmp")
        pending.write_text(current.rstrip() + "\n\n" + "\n".join(section) + "\n", encoding="utf-8")
        pending.replace(library)
    return key


def route(history, outcome):
    if outcome == "technical":
        return "retry_technical"
    if outcome == "materials_pending":
        return "materials_pending"
    if outcome == "missing_data":
        return "archived"
    if outcome in ACADEMIC:
        failures = sum(row["outcome"] in ACADEMIC for row in history)
        return "eliminated" if failures >= 2 else ACADEMIC[outcome]
    if outcome == "pass":
        return "passed"
    raise ValueError("Unknown outcome")


def init(run_id, mode, theme, *, full_paper=False, research_route="A", review_policy="standard", allocation=None):
    if mode not in {"dev", "formal"}:
        raise ValueError("Invalid research mode")
    if allocation is not None:
        if (not isinstance(allocation, dict) or set(allocation) != {"reason", "initial", "supplemental"}
                or not isinstance(allocation["reason"], str) or not allocation["reason"].strip()):
            raise ValueError("Explain the international or comparative allocation")
        for phase, total in POLICY[mode].items():
            split = allocation[phase]
            if (not isinstance(split, dict) or set(split) != {"zh", "en"}
                    or any(type(n) is not int or n < 0 for n in split.values())
                    or sum(split.values()) != total):
                raise ValueError(f"Preserve the {phase} total while allocating the two tracks")
    if full_paper and mode != "dev":
        raise ValueError("Use the formal candidate writing entry")
    if research_route not in {"A", "B"}:
        raise ValueError("Invalid research route")
    if review_policy not in {"standard", "light"} or (
            review_policy == "light" and research_route != "B"):
        raise ValueError("Light review requires a new 6.0B run")
    if mode == "dev":
        work = run_mode.start(run_id, theme, full_paper=full_paper)
        manifest = run_mode.verified_run(work)
        if sum(POLICY["dev"].values()) != manifest["workload"]["04"]["abstract_target"]:
            raise ValueError("Staged and global experimental totals differ")
    else:
        import re
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", run_id):
            raise ValueError("Invalid run ID")
        work = VERSION / "runs_candidate" / run_id
        work.mkdir(parents=True, exist_ok=False)
        workload = {"11": {"max_batches": 3, "native_search_actions": 24, "timeout_seconds": 720},
                    "07": {"revisions": 2}}
        manifest = {
            "run_id": run_id, "theme": theme, "run_mode": "formal", "scope": "formal_candidate",
            "formal_eligible": False, "workload": workload, "workload_sha256": run_mode.digest(workload),
        }
        write(work / "run_manifest.json", manifest)
    state = {"run_id": run_id, "mode": mode, "theme": theme, "review_policy": review_policy,
          "policy_sha256": digest(POLICY), "history": [], "status": "reality", "formal_eligible": False,
          "reality_first": True, "method_paths": True, "qual_search_receipts": True,
          "explanation_first": True, "issue_search": True, "topic_reasoning_required": True, "literature_tracks": True}
    if allocation is not None:
        state["literature_allocation"] = allocation
        manifest["literature_allocation_sha256"] = run_mode.digest(allocation)
        write(work / "run_manifest.json", manifest)
    if research_route == "B":
        state.update(research_route="B", status="research_exploration")
    if review_policy == "light":
        if mode == "dev":
            state["firsthand_observation"] = manifest["firsthand_observation"] = True
            state["candidate_screening"] = manifest["candidate_screening"] = True
            state["field_selection"] = manifest["field_selection"] = True
        manifest["staged_review_policy"] = {"review_policy": "light", "research_route": "B"}
        write(work / "run_manifest.json", manifest)
    write(work / "staged_topic.json", state)
    return work


def light_review(work, state, manifest=None):
    policy = state.get("review_policy", "standard")
    if policy not in {"standard", "light"}:
        raise ValueError("Unknown staged review policy")
    if policy == "light":
        if (state.get("research_route"), state.get("run_id")) != ("B", work.name):
            raise ValueError("Light review requires its original 6.0B run")
        manifest = manifest if manifest is not None else run_mode.research_run(work)
        if (manifest.get("staged_review_policy") != {"review_policy": "light", "research_route": "B"}
                or state.get("firsthand_observation") != manifest.get("firsthand_observation")
                or state.get("candidate_screening") != manifest.get("candidate_screening")
                or state.get("field_selection") != manifest.get("field_selection")
                or state.get("funnel_literature") != manifest.get("funnel_literature")
                or state.get("question_contract") != manifest.get("question_contract")
                or state.get("policy_sha256") != digest(POLICY) or state.get("theme") != manifest.get("theme")):
            raise ValueError("Staged review policy changed")
        return True
    if manifest and "staged_review_policy" in manifest:
        raise ValueError("Staged review policy changed")
    return False


def receipt(folder, journals=None):
    state = load(folder / "checkpoint.json")
    receiver = receive_external if state.get("engine") == EXTERNAL_ENGINE else receive
    return receiver(folder, journals or POLICY["journals"]), state


def issue_plan(work, state):
    plan = load(work / "issue_plan.json")
    if digest(plan) != state["issue_plan_sha256"]:
        raise ValueError("Sociological issue plan changed")
    return plan


def validate_issue_plan(plan):
    for key in ("issue", "why", "object_search", "issue_search", "theory_search"):
        if not isinstance(plan.get(key), str) or not plan[key].strip():
            raise ValueError("Explain issue placement and all three search layers")
    names = set(POLICY["journals"])
    for row in plan.get("specialist_journals", []):
        if (not all(isinstance(row.get(key), str) and row[key].strip()
                    for key in ("name", "publisher_url", "standing", "fit"))
                or not row["publisher_url"].startswith("https://") or row["name"] in names):
            raise ValueError("Added journals need separate standing, topical fit and official publisher evidence")
        names.add(row["name"])


def record_issue_plan(work, state, plan):
    if state["status"] != "issue_positioning":
        raise ValueError("Position the issue after the critical exchange")
    validate_issue_plan(plan)
    write(work / "issue_plan.json", plan)
    state.update(status="initial", issue_plan_sha256=digest(plan))


def theories(folder, state):
    accepted = []
    for batch in state["batches"]:
        if batch["status"] != "completed":
            continue
        directory = folder / batch["batch"]
        external = state.get("engine") == EXTERNAL_ENGINE
        trace = external_batch(directory / "external_batch.json")[1] if external else evidence(directory / "events.jsonl")
        for note in batch["notes"]:
            parts = note.split("|", 3)
            if len(parts) == 4 and parts[0].strip() == "THEORY":
                _, title, url, claim = (s.strip() for s in parts)
                event = url_event(url, trace)
                if external and not any(row["id"] == event and title in row["results"][0]["snippet"]
                                        and claim in row["results"][0]["snippet"] for row in trace):
                    continue
                if not event and title and url.startswith("https://doi.org/"):
                    # A reported DOI may refer to a publisher page actually returned by the tool.
                    prefix = normalize(title)
                    candidates = {
                        row["url"] for item in trace for row in item.get("results", [])
                        if isinstance(row.get("url"), str) and row.get("snippet")
                        and normalize((row.get("title") or "").split(" | ", 1)[0]) == prefix
                        and url_event(row["url"], [item])
                    }
                    if len(candidates) == 1:
                        url = candidates.pop()
                        event = url_event(url, trace)
                if event and title and claim:
                    accepted.append({"title": title, "url": url, "claim": claim, "event_id": event})
    return accepted


FUNNEL_LITERATURE = {"initial": 3, "supplemental": 30}


def literature_policy(state):
    if state.get("funnel_literature") == FUNNEL_LITERATURE and state["mode"] == "formal":
        return FUNNEL_LITERATURE
    return POLICY[state["mode"]]


def track_allocation(state, phase):
    if literature_policy(state) is FUNNEL_LITERATURE:
        return {"zh": 2, "en": 1} if phase == "initial" else {"zh": 19, "en": 11}
    configured = state.get("literature_allocation")
    if configured is not None:
        return configured[phase]
    return {"zh": 22, "en": 13} if POLICY[state["mode"]][phase] == 35 else {"zh": 3, "en": 2}


def search(work, state, phase, resume, *, budget_migration=None, external=None, screening_upgrade=None, pilot=None):
    allowed = "initial" if phase == "initial" else "supplemental"
    if state.get("integrity_hold") or state["status"] != allowed:
        raise ValueError("Search not authorized in this state; resolve integrity issues and preserve existing evidence")
    first = work / "initial"
    initial = load(first / "literature_matrix.json") if phase == "supplemental" else None
    folder = work / phase
    manifest = run_mode.verified_run(work) if state["mode"] == "dev" else None
    light = light_review(work, state, manifest)
    if light:
        load_research(work, state)
    budget = manifest["workload"]["11"] if manifest else {}
    screening = state.get("funnel_screening") and phase == "initial"
    limits = literature_policy(state)
    limit = 3 if screening else limits[phase]
    plan = issue_plan(work, state) if state.get("issue_search") else None
    journals = [*POLICY["journals"], *(row["name"] for row in plan.get("specialist_journals", []))] if plan else POLICY["journals"]
    theme = state.get("question", state["theme"]) if initial else state["theme"]
    if initial:
        theme = "补查：" + theme
    else:
        if state.get("reality_first"):
            observation = load_reality(work, state)
            focus = observation["search_focus"]
            if not isinstance(focus, str):
                focus = json.dumps(focus, ensure_ascii=False)
            theme += "；现实线索：" + focus
        if state.get("explanation_first"):
            exchange = load(work / "explanation_exchange.json")
            if state.get("research_route") == "B" and not light:
                verify_external_critical(work, exchange)
            if digest(exchange) != state["exchange_sha256"]:
                raise ValueError("Pre-search explanation or challenge changed")
            theme += "；比较候选解释与反诘提出的机制：" + exchange["search_focus"]
        theme = "初查：" + theme + "。同时单列经典理论与权威解释。"
    if plan:
        theme = state.get("question_contract", {}).get("core_question") or (state.get("question", state["theme"]) if initial else state["theme"])
    config = {"theme": theme, "target": limit, "topic_search_phase": phase,
              "journals": journals, "max_batches": budget.get("max_batches", 3),
              "timeout_seconds": budget.get("timeout_seconds", 720),
              "excluded_titles": [row["title"] for row in initial["rows"]] if initial else []}
    if limits is FUNNEL_LITERATURE and phase == "supplemental":
        config["funnel_literature"] = "3+30"
        prior_config = load(folder / "checkpoint.json")["config"] if resume else None
        if external is None and (prior_config is None or "native_actions_per_batch" in prior_config):
            config.update(native_actions_per_batch=10, papers_per_batch=5)
    if state.get("literature_tracks"):
        allocation = {"zh": 2, "en": 1} if screening else track_allocation(state, phase)
        english = POLICY["journals"][-2:]
        config["tracks"] = {
            "zh": {"journals": POLICY["journals"][:-2], "target": allocation["zh"]},
            "en": {"journals": english, "target": allocation["en"]},
        }
        config["max_batches"] = 8 if config.get("native_actions_per_batch") else 6
    if plan:
        config["search_guidance"] = {
            **plan, "candidate_question": load(work / "explanation_exchange.json")["candidate_question"],
        }
    if manifest:
        base_limit = run_mode.load(run_mode.CONTROL / "dev_profile.json")["11"]["topic_batches_per_phase"]
        auth_file = work / f"{phase}_budget_authorization.json"
        if auth_file.is_file():
            grant = load(auth_file)
            extra = grant.get("additional_batches")
            if (grant.get("run_id") == manifest["run_id"]
                    and grant.get("manifest_sha256") == hashlib.sha256((work / "run_manifest.json").read_bytes()).hexdigest()
                    and grant.get("scope") == phase
                    and grant.get("base_batches") == base_limit
                    and type(extra) is int and extra >= 1
                    and isinstance(grant.get("authorization"), str) and grant["authorization"].strip()):
                base_limit += extra
        if phase == "initial" and not screening:
            base_limit += state.get("funnel_initial_screened_batches", 0)
        config.update(run_mode="dev", search_action_budget=budget["native_search_actions"],
                      workload_sha256=manifest["workload_sha256"], topic_batch_budget=True,
                      max_batches=base_limit)
    original_rows = []
    if initial:
        if light:
            verify_light_literature(work, state, "initial")
        initial, original = receipt(first, journals)
        if digest(initial) != state["initial_sha256"]:
            raise ValueError("Initial evidence changed after review")
        selected = initial["rows"][:limits["initial"]]
        if state.get("literature_tracks"):
            selected = initial["rows"]
        ids = {row["observation_id"] for paper in selected
               for row in paper["provenance"]}
        original_rows = [row for row in original["observations"] if row["observation_id"] in ids]
    bundle = collect(config, folder, VERSION / "search_prompt.txt", SCHEMA, resume=resume,
                     budget_migration=budget_migration, external=external, screening_upgrade=screening_upgrade, pilot=pilot,
                     initial_observations=original_rows if config.get("topic_batch_budget") or config.get("tracks") else ())
    matrix, checkpoint = receipt(folder, journals)
    if plan:
        write(folder / "journal_tiers.json", {
            "core_nine": [row["article_id"] for row in matrix["rows"] if row["journal"] in POLICY["journals"]],
            "specialist": [row["article_id"] for row in matrix["rows"] if row["journal"] not in POLICY["journals"]],
        })
    tracks = track_counts(config, checkpoint["observations"], original_rows)
    complete = all(row["deficit"] == 0 for row in tracks.values())
    if tracks:
        write(folder / "language_tracks.json", tracks)
    if phase == "initial":
        theory_rows = theories(folder, checkpoint)
        write(folder / "theories.json", theory_rows)
        count = matrix["verified_rows"]
        ready = complete and count >= limit and bool(theory_rows)
    else:
        # Two independent collectors reuse batch names; scope these IDs before cross-stage merging.
        scoped = [dict(row, observation_id="supplemental:" + row["observation_id"])
                  for row in checkpoint["observations"]]
        merged, conflicts = group([*original_rows, *scoped])
        count = len(merged)
        ready = complete and count >= sum(limits.values())
        if ready and bundle["status"] not in {"experimental_budget_exceeded", "web_budget_exceeded", "search_strategy_review_required", "token_budget_paused"}:
            write(work / "merged_literature.json", {"rows": merged, "conflicts": conflicts,
                  "initial_sha256": digest(initial), "supplemental_sha256": digest(matrix)})
    if ready and bundle["status"] not in {"experimental_budget_exceeded", "web_budget_exceeded", "search_strategy_review_required", "token_budget_paused"}:
        if light or tracks:
            state[f"{phase}_receipt_sha256"] = literature_receipt_hash(work, phase)
        if light:
            if phase == "initial":
                state.update(initial_sha256=digest(matrix),
                             status=("funnel_screened" if screening else
                                     "preliminary_review" if state["mode"] == "formal" else "supplemental"),
                             question=state.get("question_contract", {}).get("core_question") or
                             load(work / "explanation_exchange.json")["candidate_question"])
            else:
                state.update(merged_sha256=digest(load(work / "merged_literature.json")), status="final_review")
        else:
            state["status"] = "preliminary_review" if phase == "initial" else "final_review"
    state["latest_search"] = {"phase": phase, "verified_count": count,
                              "collection_sha256": matrix["collection_sha256"], "tracks": tracks}
    return {"phase": phase, "count": count, "status": state["status"], "collection_status": bundle["status"]}


def literature_next(checkpoint, count, target):
    config = checkpoint["config"]
    skipped = set(checkpoint.get("login_preflight_only_batches", []))
    batches = [row for row in checkpoint["batches"] if row["batch"] not in skipped]
    remaining = max(0, config["max_batches"] - len(batches))
    events = sum(row.get("search_events", 0) for row in batches)
    budget = config.get("search_action_budget")
    exhausted = remaining == 0 or (not config.get("topic_batch_budget") and budget is not None and events >= budget)
    if checkpoint.get("token_pause") or any(row.get("pause_reason") for row in batches):
        action = "stop"
    elif count >= target:
        action = "verify"
    elif exhausted:
        action = "stop"
    else:
        action = "resume_deficit"
    return {"action": action, "count": count, "target": target, "deficit": max(0, target - count),
            "batch_limit": config["max_batches"], "used_batches": len(batches), "remaining_batches": remaining,
            "recorded_search_events": events, "search_action_budget": budget}


def advance(work, state):
    phase = state["status"]
    if phase == "literature_budget_exhausted":
        prior = state["stop_decision"]
        phase = prior["phase"]
        folder = work / phase
        checkpoint = load(folder / "checkpoint.json")
        limit = run_mode.load(run_mode.CONTROL / "dev_profile.json")["11"]["topic_batches_per_phase"]
        auth_file = work / f"{phase}_budget_authorization.json"
        if auth_file.is_file():
            grant = load(auth_file)
            extra = grant.get("additional_batches")
            manifest = load(work / "run_manifest.json")
            if (grant.get("run_id") == manifest["run_id"]
                    and grant.get("manifest_sha256") == hashlib.sha256((work / "run_manifest.json").read_bytes()).hexdigest()
                    and grant.get("scope") == phase
                    and grant.get("base_batches") == limit
                    and type(extra) is int and extra >= 1
                    and isinstance(grant.get("authorization"), str) and grant["authorization"].strip()):
                limit += extra
        if state["mode"] != "dev" or checkpoint["config"]["max_batches"] >= limit:
            return {"action": "already_stopped", "status": state["status"], "decision": prior}
        matrix, _ = receipt(folder, checkpoint["config"]["journals"])
        if (digest(checkpoint) != prior["checkpoint_sha256"]
                or matrix["collection_sha256"] != prior["collection_sha256"]):
            raise ValueError("Prior checkpoint or verified literature differs from the stop record")
        state["status"] = phase
        state["budget_resume"] = {"phase": phase, "prior_stop": prior, "new_batch_limit": limit}
        write(work / "staged_topic.json", state)
    if phase not in {"initial", "supplemental"}:
        return {"action": "wait_for_stage_input", "status": phase}
    folder = work / phase
    checkpoint_path = folder / "checkpoint.json"
    if not checkpoint_path.exists():
        result = search(work, state, phase, False)
        if state["status"] != phase or state["mode"] != "dev":
            return result
    checkpoint = load(checkpoint_path)
    config = checkpoint["config"]
    if checkpoint.get("engine") == EXTERNAL_ENGINE:
        receipt(folder, config["journals"])
        return {"action": "wait_for_external_batch", "status": phase}
    if state["mode"] == "dev" and (
            not config.get("topic_batch_budget")
            or state.get("budget_resume", {}).get("new_batch_limit", 0) > config["max_batches"]):
        migration = state.get("budget_resume", {}).get("prior_stop", {})
        if migration.get("checkpoint_sha256") != digest(checkpoint):
            raise ValueError("Legacy continuation requires the verified prior stop record")
        result = search(work, state, phase, True, budget_migration=digest(checkpoint))
        if state["status"] != phase:
            return result
        checkpoint = load(checkpoint_path)
        config = checkpoint["config"]
    result = load(folder / "abstract_collection.json")
    catalog, _ = receipt(folder, config["journals"])
    count = catalog["verified_rows"]
    assessed = state.get("latest_search", {})
    if (phase == "supplemental" and assessed.get("phase") == phase
            and assessed.get("collection_sha256") == catalog["collection_sha256"]):
        count = assessed["verified_count"] - literature_policy(state)["initial"]
    tracks = assessed.get("tracks", {}) if assessed.get("collection_sha256") == catalog["collection_sha256"] else {}
    if tracks:
        count = config["target"] - sum(row["deficit"] for row in tracks.values())
    decision = literature_next(checkpoint, max(0, count), config["target"])
    if tracks:
        decision["tracks"] = tracks
    decision.update(phase=phase, origin="controller", collection_id=result["collection_id"],
                    collection_sha256=catalog["collection_sha256"],
                    checkpoint_sha256=digest(checkpoint))
    if checkpoint["batches"] and checkpoint["batches"][-1]["status"] == "failed":
        decision.update(action="retry_technical", failure=checkpoint["batches"][-1]["failure"])
    elif result["status"] == "experimental_budget_exceeded":
        decision.update(action="stop", failure_kind="resource_limit",
                        reason="Recorded search events exceeded the experimental budget")
        state["status"] = "literature_budget_exhausted"
        state["stop_decision"] = decision
    elif decision["action"] == "verify" and phase == "initial" and not load(folder / "theories.json"):
        if theories(folder, checkpoint):
            decision["collection"] = search(work, state, phase, True)
        else:
            decision.update(action="wait_for_theory_evidence", failure_kind="unverified_evidence")
    elif decision["action"] == "stop":
        state["status"] = "literature_budget_exhausted"
        decision["failure_kind"] = "resource_limit"
        decision["reason"] = "Effective literature target not reached within the remaining batch and search limits"
        decision["unverified_count"] = len(result.get("unverified", []))
        state["stop_decision"] = decision
    elif decision["action"] == "resume_deficit":
        migration = state.get("budget_resume", {}).get("prior_stop", {}).get("checkpoint_sha256")
        if migration and digest(checkpoint) == migration:
            decision["collection"] = search(work, state, phase, True, budget_migration=migration)
        else:
            decision["collection"] = search(work, state, phase, True)
        if state["status"] == phase and state["mode"] == "dev":
            state.setdefault("autonomous_steps", []).append(decision)
            write(work / "staged_topic.json", state)
            return advance(work, state)
    state.setdefault("autonomous_steps", []).append(decision)
    return decision


def validate_sociology_review(report):
    assessment = report.get("sociology_review", {})
    for key in ("value", "increment", "theory", "feasibility", "evidence"):
        row = assessment.get(key, {})
        if (row.get("judgment") not in {"pass", "revise", "pending", "insufficient"}
                or not isinstance(row.get("reason"), str) or not row["reason"].strip()):
            raise ValueError(f"Independent review must assess {key} separately")
    increment = assessment["increment"]
    if (increment.get("kind") not in {"theory", "mechanism", "typology", "condition", "description", "none"}
            or increment.get("basis") not in {"substantive", "overlap", "unverified", "undetermined"}):
        raise ValueError("State the contribution type and basis of the increment judgment")
    if increment["basis"] == "overlap":
        neighbors = increment.get("neighbors", [])
        if not neighbors or any(
                row.get("reading") not in {"fulltext", "relevant_body"}
                or not all(isinstance(row.get(key), str) and row[key].strip()
                           for key in ("url", "locator", "claim", "scope"))
                or not row["url"].startswith("https://") for row in neighbors):
            raise ValueError("A definitive overlap judgment requires verified near-neighbor text")
    development = assessment.get("development", {})
    if (development.get("disposition") not in {"proceed", "verify", "local_revision", "reframe", "eliminate"}
            or not all(isinstance(development.get(key), str) and development[key].strip()
                       for key in ("reason", "research_question"))):
        raise ValueError("Record a developmental recommendation and its rationale")
    outcome = report["outcome"]
    if outcome == "increment" and increment["basis"] in {"unverified", "undetermined"}:
        raise ValueError("Unverified overlap cannot be the basis of an academic rejection")
    if outcome in {"pass", "academic_pass", "materials_pending", "missing_data"}:
        increment_ok = increment["judgment"] == "pass" or (
            outcome == "academic_pass" and increment["judgment"] == "pending"
            and increment["basis"] in {"unverified", "undetermined"})
        if (any(assessment[key]["judgment"] != "pass" for key in ("value", "theory"))
                or increment["kind"] == "none" or not increment_ok):
            raise ValueError("Academic approval requires value, increment and theory judgments")
    if outcome == "pass" and any(assessment[key]["judgment"] != "pass" for key in ("feasibility", "evidence")):
        raise ValueError("Design approval requires feasible materials and stage-appropriate evidence")


LIGHT_QUESTIONS = ("worth_writing", "material_support", "conclusion_limits")
LIGHT_REVIEW_HEADING = "\n## 6.0B light\n"


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_light_report(report):
    if not all(nonempty_text(report.get(key)) for key in
               ("outcome", "question", "design", "model", "invocation_id", "evidence_sha256")):
        raise ValueError("Light review requires its downstream handoff fields")
    assessment = report.get("light_review")
    if not isinstance(assessment, dict):
        raise ValueError("Supply a light_review object answering three questions")
    for key in LIGHT_QUESTIONS:
        row = assessment.get(key)
        if not isinstance(row, dict) or not nonempty_text(row.get("conclusion")):
            raise ValueError(f"Light review requires an explicit conclusion for {key}")
    worth = assessment["worth_writing"]
    if report["outcome"] == "increment" and worth.get("basis") not in {"overlap", "substantive"}:
        raise ValueError("Specify the verified basis of an increment rejection")
    if worth.get("basis") == "overlap":
        neighbors = worth.get("neighbors")
        if not isinstance(neighbors, list) or not neighbors or any(
                not isinstance(row, dict) or row.get("reading") not in {"fulltext", "relevant_body"}
                or not all(nonempty_text(row.get(key)) for key in ("url", "locator", "claim", "scope"))
                or not row["url"].startswith("https://") for row in neighbors):
            raise ValueError("A definitive overlap judgment requires verified near-neighbor text")
    if not isinstance(report.get("method_assessment"), dict):
        raise ValueError("A method assessment is required")


def validate_question_origin(report, events):
    origin = report.get("light_review", {}).get("question_origin")
    if (not isinstance(origin, dict) or origin.get("verdict") not in
            {"action_derived", "news_framed", "insufficient"}
            or not nonempty_text(origin.get("conclusion"))):
        raise ValueError("Independently assess how the evidence generated the question")
    if origin["verdict"] == "action_derived":
        ids = origin.get("event_ids")
        if (not isinstance(ids, list) or not all(isinstance(item, str) and item in events for item in ids)
                or not ids):
            raise ValueError("Ground the origin judgment in traceable firsthand observations")
    elif report["outcome"] in {"pass", "missing_data", "materials_pending"}:
        raise ValueError("Revise the question before accepting its academic value")


def verify_light_material(work, path, decision):
    from qual_materials import read_materials

    if decision["status"] not in {"ready", "missing"}:
        return
    folder = work.resolve() / "qualitative" / decision["search_attempt"]
    if folder.resolve() != folder:
        raise ValueError(f"{path}: search attempt must belong to this run")
    contained(folder, "material_receipt.json")
    receipt = load(folder / "material_receipt.json")
    events_name = "external_materials.json" if receipt.get("engine") == EXTERNAL_ENGINE else "events.jsonl"
    for name in ("conversion.json", events_name, "response.json"):
        contained(folder, name)
    budget = run_mode.research_run(work)["workload"]["11"]["native_search_actions"]
    replay = read_materials(folder, budget)
    if (receipt.get("formal_eligible") is not False
            or receipt.get("material_kind") != "qualitative_empirical"
            or any(receipt.get(key) != value for key, value in replay.items())):
        raise ValueError(f"{path}: material does not match its original source receipt")


def verify_review_materials(work, report, *, light):
    for path in ("secondary_interviews", "online_qualitative"):
        decision = report["method_assessment"]["paths"][path]
        verify_material_review(work, path, decision, report["question"])
        if light:
            verify_light_material(work, path, decision)


def verified_topic_review_files(work, report, expected_request=None):
    reference = report.get("provider_receipt")
    if not isinstance(reference, dict) or not nonempty_text(reference.get("path")):
        raise ValueError("Formal topic review requires its independent provider receipt")
    receipt = contained(work, reference["path"])
    if receipt.name != "provider_receipt.json" or sha(receipt) != reference.get("sha256"):
        raise ValueError("Formal topic review receipt changed")
    invocation, request, response = external_receipt(receipt.parent, "topic_review")
    task = load(request)
    if (request.name != "request.json" or task.get("evidence_sha256") != report.get("evidence_sha256")
            or expected_request is not None and digest(task) != digest(expected_request)
            or invocation["invocation_id"] != report.get("invocation_id")
            or invocation["model"] != report.get("model")
            or load(response) != {key: value for key, value in report.items() if key != "provider_receipt"}):
        raise ValueError("Formal topic review request, report or invocation changed")
    return receipt, request, response


def bind_research_question(work, state, core_question, empirical_question, field, *, reason=None):
    """Register the research question with its empirical scope, never from a reviewer verdict."""
    if not all(nonempty_text(value) for value in (core_question, empirical_question, field)):
        raise ValueError("The core question, empirical question and research field must be explicit")
    prior = state.get("question_contract")
    contract = {"core_question": core_question, "empirical_question": empirical_question, "field": field}
    if prior == contract:
        return
    if prior:
        if not nonempty_text(reason):
            raise ValueError("An academic rationale is required to revise the original question")
        state.setdefault("question_revisions", []).append(
            {"before": prior, "after": contract, "academic_reason": reason})
    manifest_path = work / "run_manifest.json"
    manifest = load(manifest_path)
    state["question_contract"] = manifest["question_contract"] = contract
    state["question"] = core_question
    write(manifest_path, manifest)


def middle_advice(state, report):
    """Intermediate review informs research; only verified integrity issues block progression."""
    for field in ("factual_errors", "argument_issues", "improvement_suggestions"):
        items = report.get(field)
        if not isinstance(items, list) or not all(
                nonempty_text(item) or isinstance(item, dict) and any(
                    nonempty_text(item.get(key)) for key in ("issue", "error", "suggestion", "description"))
                for item in items):
            raise ValueError(f"Interim review must distinguish {field}")
    boundary = report.get("evidence_boundary")
    if not (nonempty_text(boundary) or isinstance(boundary, dict) and nonempty_text(boundary.get("inference"))):
        raise ValueError("Explain what the present evidence can and cannot support")
    status = report.get("integrity")
    if status not in {"clear", "unresolved", "confirmed_violation"}:
        raise ValueError("Report integrity separately from limitations of the design")
    if status != "clear" and not nonempty_text(report.get("integrity_evidence")):
        raise ValueError("An integrity issue requires a specific source and reason")
    state["history"].append(report)
    state["evidence_boundary"] = report["evidence_boundary"]
    if status != "clear":
        state["integrity_hold"] = report["integrity_evidence"]
        return
    state.pop("integrity_hold", None)
    state["review_phase"] = "initial"
    state["status"] = "design_review" if state["status"] == "preliminary_review" else "supplemental"


def review(work, state, report):
    if state["status"] not in {"preliminary_review", "design_review", "final_review", "materials_pending", *ACADEMIC.values()}:
        raise ValueError("No academic review is due")
    final = state["status"] == "final_review" or state.get("review_phase") == "final"
    light = light_review(work, state)
    if light:
        if not final and state["mode"] != "formal":
            raise ValueError("Experimental light review is only due after supplemental search")
        if final:
            validate_light_report(report)
        if final and state.get("firsthand_observation"):
            packet = load_research(work, state)
            event_packet = packet["event_packet"]
            validate_question_origin(report, firsthand_events(
                packet["reality"], compare_events(event_packet), event_packet["sources"]))
        exchange = load(work / "explanation_exchange.json")
        if report.get("invocation_id") in {exchange.get("research_actor"), exchange.get("critical_actor")}:
            raise ValueError("Light review requires a separate invocation from the researcher and challenger")
        if state["mode"] == "formal" and state["status"] == "preliminary_review" and report.get("outcome") == "pass":
            raise ValueError("Formal initial review must precede the design review")
    strict = not light or state["mode"] == "formal"
    external_topic_review = light and state["mode"] == "formal"
    if external_topic_review:
        verified_topic_review_files(work, report, prepare(work, state))
    source = work / ("merged_literature.json" if final else "initial/literature_matrix.json")
    theory = work / "initial/theories.json"
    if ((strict and ((not external_topic_review and report.get("model") != "gpt-6.2-sol")
                     or not nonempty_text(report.get("model")) or not nonempty_text(report.get("reason"))))
            or not report.get("invocation_id")
            or report["evidence_sha256"] != evidence_hash(work, state, source, theory)
            or not report.get("question")):
        raise ValueError("Review must bind evidence and state a substantive reason")
    if any(row["invocation_id"] == report["invocation_id"] for row in state["history"]):
        raise ValueError("Duplicate review invocation")
    contract = state.get("question_contract")
    if contract and report["question"] != contract["core_question"]:
        raise ValueError("Review cannot replace the registered core academic question")
    if contract and not final:
        middle_advice(state, report)
        return
    outcome = report["outcome"]
    if strict and state.get("topic_reasoning_required") and outcome != "technical":
        validate_sociology_review(report)
    if strict and state.get("topic_reasoning_required") and outcome in {"academic_pass", "pass", "missing_data", "materials_pending"}:
        bundles = report.get("topic_reasoning", {})
        for stage in TASKS:
            check_topic_reasoning(stage, bundles.get(stage, {}), {"verdict": "READY"})
    if strict and outcome in {"pass", "academic_pass", "missing_data", "materials_pending"} and report.get("academic_value") != "pass":
        raise ValueError("An explicit academic value pass is required")
    if (light and final) or (state.get("reality_first") and outcome in {"pass", "missing_data"}):
        packet = report.get("research_case", {})
        if (not isinstance(packet, dict) or packet.get("core_question") != report["question"]
                or not packet.get("context")):
            raise ValueError("Attach the reviewed question, context and theory-derived expectations")
        expectations = packet.get("hypotheses_or_propositions")
        if (not isinstance(expectations, list) or not expectations
                or not all(isinstance(item, str) and item.strip() for item in expectations)):
            raise ValueError("Attach nonempty hypotheses, propositions or research subquestions")
    if strict and outcome == "pass" and report.get("data_feasibility") != "pass":
        raise ValueError("Data feasibility must pass before additional search or freeze")
    if outcome == "academic_pass":
        if final or state["status"] == "design_review":
            raise ValueError("Academic-only approval belongs to the initial topic review")
        state["history"].append(report)
        state["question"] = report["question"]
        state["status"] = "design_review"
        return
    method = None
    if (light or state.get("method_paths")) and outcome in {"pass", "missing_data", "materials_pending"}:
        method = select_method(report.get("method_assessment"), outcome)
        if light or state.get("qual_search_receipts"):
            verify_review_materials(work, report, light=light)
    if outcome == "missing_data":
        if not light and report.get("data_feasibility") != "blocked":
            raise ValueError("Missing-data classification requires a data blocker")
        case = report["archive"]
        if case.get("run") != state["run_id"] or case.get("question") != report["question"]:
            raise ValueError("Archive must describe the reviewed question in this run")
        state["library_key"] = archive(case)
    result = route(state["history"], outcome)
    state["history"].append(report)
    state["review_phase"] = "final" if final else "initial"
    state["question"] = report["question"]
    if result == "passed":
        if method:
            state["research_method"] = method
        state["status"] = "s08_ready" if final else "supplemental"
        if light and final:
            state["final_review_sha256"] = digest(report)
        if not final:
            state["initial_sha256"] = digest(load(source))
    elif result != "retry_technical":
        state["status"] = result


def freeze(work, state):
    if state["status"] != "s08_ready":
        raise ValueError("A final positive independent review is required")
    evidence_sha = evidence_hash(work, state, work / "merged_literature.json",
                                 work / "initial/theories.json")
    final = state["history"][-1]
    light = light_review(work, state)
    if light and (final.get("outcome") != "pass" or digest(final) != state.get("final_review_sha256")):
        raise ValueError("Accepted light review changed")
    if final["evidence_sha256"] != evidence_sha or final["question"] != state["question"]:
        raise ValueError("Reviewed question or evidence changed")
    design = final.get("design")
    if not isinstance(design, str) or not design.strip():
        raise ValueError("S08 requires a reviewed study design")
    method = state.get("research_method")
    if (light or state.get("method_paths")) and method != select_method(final.get("method_assessment"), "pass"):
        raise ValueError("Reviewed design and method handoff do not match")
    if light:
        if state["mode"] == "formal":
            for report in state["history"]:
                verified_topic_review_files(work, report)
        verify_review_materials(work, final, light=True)
    elif state.get("qual_search_receipts") and method["path"] != "quantitative":
        path = method["path"]
        verify_material_review(work, path, final["method_assessment"]["paths"][path], final["question"])
    write(work / "s08_topic.json", {"stage": "S08", "question": final["question"], "design": design,
          "research_case": final.get("research_case"),
          **({"question_contract": state["question_contract"], "evidence_boundary": state.get("evidence_boundary")}
             if state.get("question_contract") else {}),
          "research_method": method,
          "evidence_sha256": evidence_sha, "review_sha256": digest(final), "mode": state["mode"],
          "formal_eligible": False, "scope": "experimental" if state["mode"] == "dev" else "formal_candidate"})
    state["status"] = "frozen"


def load_reality(work, state):
    packet = load(work / "reality.json")
    if digest(packet) != state["reality_sha256"]:
        raise ValueError("Reality evidence changed")
    return packet


def record_reality(work, state, packet):
    if state["status"] != "reality":
        raise ValueError("Reality evidence is already recorded for this run")
    if not packet.get("phenomenon") or not packet.get("search_focus") or not packet.get("sources"):
        raise ValueError("Supply a phenomenon, literature search focus and traceable reality sources")
    for source in packet["sources"]:
        if not all(source.get(key) for key in ("url", "kind", "supports", "limits")):
            raise ValueError("Record the source and its limits")
    write(work / "reality.json", packet)
    state["reality_sha256"] = digest(packet)
    state["status"] = "explanation_exchange" if state.get("explanation_first") else "initial"


def verify_external_literature(work, state, papers, theory):
    locks = []
    for phase in ("initial", "supplemental"):
        folder = work / phase
        checkpoint = folder / "checkpoint.json"
        if not checkpoint.is_file():
            continue
        saved = load(checkpoint)
        if saved.get("engine") != EXTERNAL_ENGINE:
            continue
        plan = issue_plan(work, state) if state.get("issue_search") else {}
        journals = [*POLICY["journals"], *(row["name"] for row in plan.get("specialist_journals", []))]
        matrix = receive_external(folder, journals, publish=False)
        locks.extend([checkpoint, folder / "abstract_collection.json"])
        for batch in saved["batches"]:
            if batch["status"] != "completed":
                continue
            manifest = contained(folder, Path(batch["batch"]) / "external_batch.json")
            locks.append(manifest)
            locks.extend(contained(manifest.parent, row["file"]) for row in load(manifest)["snapshots"])
        if phase == "initial" and (theories(folder, saved) != load(theory)
                                   or state.get("initial_sha256", digest(matrix)) != digest(matrix)):
            raise ValueError("External initial literature or theory changed")
        expected = papers.get("supplemental_sha256") if phase == "supplemental" else papers.get("initial_sha256")
        if expected is not None and expected != digest(matrix):
            raise ValueError("External literature changed after merge")
        if papers.get("mode") == "abstract_only" and phase == "initial" and matrix != papers:
            raise ValueError("External evidence matrix changed")
    return locks


def literature_receipt_hash(work, phase):
    folder = work.resolve() / phase
    if folder.resolve() != folder:
        raise ValueError(f"Accepted {phase} literature must belong to this run")
    checkpoint = load(contained(folder, "checkpoint.json"))
    bundle = load(contained(folder, "abstract_collection.json"))
    if checkpoint["batches"] != bundle["batches"]:
        raise ValueError(f"Accepted {phase} checkpoint and collection receipts differ")
    names = ["checkpoint.json", "abstract_collection.json", "literature_matrix.json"]
    if phase == "initial":
        names.append("theories.json")
    for batch in checkpoint["batches"]:
        if batch["status"] != "completed":
            continue
        directory = Path(batch["batch"])
        if checkpoint.get("engine") == EXTERNAL_ENGINE:
            name = directory / "external_batch.json"
            names.append(name)
            names.extend(directory / row["file"] for row in load(contained(folder, name))["snapshots"])
        else:
            names.extend(directory / name for name in ("events.jsonl", "response.json", "login_status.json"))
    return digest({Path(name).as_posix(): sha(contained(folder, name)) for name in names})


def verify_light_literature(work, state, phase):
    expected = state.get(f"{phase}_receipt_sha256")
    if not expected or expected != literature_receipt_hash(work, phase):
        raise ValueError(f"Accepted {phase} literature receipt or raw source changed")
    return expected


def evidence_hash(work, state, path, theory):
    evidence = {"papers": load(path), "theories": load(theory)}
    if state.get("question_contract"):
        evidence["question_contract"] = state["question_contract"]
    light = light_review(work, state)
    if light:
        evidence["initial_receipt_sha256"] = verify_light_literature(work, state, "initial")
        if digest(load(work / "initial/literature_matrix.json")) != state.get("initial_sha256"):
            raise ValueError("Accepted initial literature changed")
        if path.name == "merged_literature.json":
            evidence["supplemental_receipt_sha256"] = verify_light_literature(work, state, "supplemental")
            if digest(evidence["papers"]) != state.get("merged_sha256"):
                raise ValueError("Accepted merged literature changed")
        evidence.update(run_id=state["run_id"], review_policy="light")
    if state.get("literature_tracks") and not light:
        phases = ("initial", "supplemental") if path.name == "merged_literature.json" else ("initial",)
        for phase in phases:
            receipt_sha256 = literature_receipt_hash(work, phase)
            if receipt_sha256 != state.get(f"{phase}_receipt_sha256"):
                raise ValueError(f"Accepted {phase} track receipts changed")
            evidence[f"{phase}_receipt_sha256"] = receipt_sha256
    verify_external_literature(work, state, evidence["papers"], theory)
    if state.get("reality_first"):
        evidence["reality"] = load_reality(work, state)
    if state.get("explanation_first"):
        exchange = load(work / "explanation_exchange.json")
        if digest(exchange) != state["exchange_sha256"]:
            raise ValueError("Pre-search explanation or challenge changed")
        evidence["explanation_exchange"] = exchange
    if state.get("issue_search"):
        evidence["issue_plan"] = issue_plan(work, state)
        comparison = load(work / "event_comparison.json")
        if digest(comparison) != state["event_comparison_sha256"]:
            raise ValueError("Pre-search event comparison changed")
        evidence["event_comparison"] = comparison
    if state.get("research_route") == "B":
        research = load_research(work, state)
        if light and state["mode"] == "formal":
            verify_critical(work, research["exchange"])
        elif not light:
            verify_external_critical(work, research["exchange"])
        evidence["research_packet"] = research
    return digest(evidence)


def load_research(work, state):
    research = load(work / "research_packet.json")
    if digest(research) != state["research_packet_sha256"]:
        raise ValueError("Autonomous research packet changed")
    if state.get("review_policy") == "light":
        comparison = load(work / "event_comparison.json")
        if (digest(comparison) != state["event_comparison_sha256"]
                or comparison.get("run_id") != state["run_id"]
                or comparison.get("input_sha256") != digest(research["event_packet"])
                or comparison.get("reality_sha256") != digest(load_reality(work, state))
                or comparison.get("exchange_sha256") != digest(research["exchange"])
                or digest(load(work / "explanation_exchange.json")) != comparison["exchange_sha256"]):
            raise ValueError("Research packet or event comparison binding changed")
    return research


def verify_external_critical(work, exchange):
    receipt = exchange.get("critical_receipt", {})
    if "provider_receipt" not in receipt:
        return False
    file = contained(work, receipt["provider_receipt"])
    if file.name != "provider_receipt.json" or hashlib.sha256(file.read_bytes()).hexdigest() != receipt["provider_receipt_sha256"]:
        raise ValueError("Independent challenge receipt changed")
    record, request, response = external_receipt(file.parent, "critical")
    if (record["invocation_id"] != exchange["critical_actor"]
            or record["invocation_id"] == exchange["research_actor"]
            or load(response) != {k: v for k, v in exchange.items() if k != "critical_receipt"}):
        raise ValueError("Independent challenge does not match the exchange")
    return True


def verify_critical(work, exchange):
    if (not nonempty_text(exchange.get("critical_actor"))
            or exchange["critical_actor"] == exchange.get("research_actor")
            or not isinstance(exchange.get("critical_receipt"), dict)):
        raise ValueError("Independent challenge requires a distinct completed invocation")
    if not verify_external_critical(work, exchange):
        receipt = exchange["critical_receipt"]
        for kind in ("events", "response"):
            file = (work / receipt[kind]).resolve()
            if not file.is_relative_to(work.resolve()):
                raise ValueError("Independent challenge files must belong to this run")
            if hashlib.sha256(file.read_bytes()).hexdigest() != receipt[f"{kind}_sha256"]:
                raise ValueError("Independent challenge receipt changed")
        calls = [json.loads(line) for line in (work / receipt["events"]).read_text(
            encoding="utf-8-sig").splitlines()]
        if ([row["thread_id"] for row in calls if row["type"] == "thread.started"] != [exchange["critical_actor"]]
                or not any(row["type"] == "turn.completed" for row in calls)):
            raise ValueError("Independent challenge lacks a completed Codex invocation")


def screen_candidate_questions(exchange, events):
    screening = exchange.get("candidate_screening")
    if not isinstance(screening, dict) or not nonempty_text(screening.get("comparison_reason")):
        raise ValueError("Explain the comparative judgment before literature search")
    candidates = screening.get("candidates")
    if not isinstance(candidates, list):
        raise ValueError("Record the questions considered during screening")
    selected = screening.get("selected_question")
    if selected is None and not candidates:
        # Observations with no common basis can stop before generating questions.
        return False
    questions = set()
    for row in candidates:
        if not isinstance(row, dict) or not all(nonempty_text(row.get(key)) for key in (
                "question", "common_basis", "mechanism", "explanatory_value", "decision_reason")):
            raise ValueError("For each candidate record its common basis, mechanism and explanatory value")
        key = normalize(row["question"])
        if not key or key in questions:
            raise ValueError("Compare distinct candidate questions")
        questions.add(key)
        ids = row.get("event_ids")
        if (not isinstance(ids, list) or not all(isinstance(item, str) and item in events for item in ids)
                or not ids):
            raise ValueError("Each question needs a traceable firsthand observation")
    if len(questions) < 2:
        raise ValueError("Compare at least two distinct questions from the observation set")
    if selected is None:
        return False
    if (not nonempty_text(selected) or selected != exchange.get("candidate_question")
            or selected not in [row["question"] for row in candidates]):
        raise ValueError("Literature search must follow the selected candidate")
    return True


FIELD_SELECTION_INSTRUCTION = (
    "真实性是入选底线。先说明发现事件中的关系角色、相冲突的规则或行动期待、可以区分的解释。"
    "产品使用、技术故障、消费操作和生活技巧通常淘汰；有来源能观察到组织、家庭或群体关系时才考虑。"
    "先固定核心学术问题，再比较发现情境和至少一个不同情境。逐项写明经验锚点、关系角色、"
    "可观察的机制与竞争解释、材料及取证限制，按解释和取证能力取舍。经验锚点须引用事件 ID，"
    "可以引用发现事件说明经验桥梁，但须说明它能支持什么以及目标情境哪里仍待核。"
    "初选场域后查公开亲历并记录反例或可能推翻解释的观察，再据实形成具体问句并初核材料。"
    "没有可观察场域就令 selected_question 为 null 并说明障碍；不得把设想作为已观察事实。"
    "在 exchange.field_selection 写 discovery_event_ids、selected_field、decision_reason、"
    "candidates。按发现场域、备选场域的顺序记录。每项含 context、anchor_event_ids、empirical_basis、social_relations、"
    "empirical_tension、mechanism_test、material_limits；context 是各场域的唯一名称。"
    "field_selection 另写 observation_event_ids 和 feasibility，记录入选场域实际观察、"
    "来源边界及剩余缺口。转场时 observation_event_ids 须包含发现事件之外的新事件。"
    "入选项 academic_question 须与 exchange.academic_question 一致，question 须为入选场域的具体问句。"
    "让 exchange.search_focus 和 issue_plan 随具体问句对齐。"
)


def validate_field_selection(exchange, events):
    field = exchange.get("field_selection")
    if not isinstance(field, dict):
        raise ValueError("Record the empirical field comparison before literature search")

    def event_ids(record, key):
        ids = record.get(key)
        if not isinstance(ids, list) or not ids or not all(
                isinstance(item, str) and item in events for item in ids):
            raise ValueError(f"{key} must refer to traceable firsthand events")
        return set(ids)

    discovery = event_ids(field, "discovery_event_ids")
    observation = event_ids(field, "observation_event_ids")
    candidates = field.get("candidates")
    if not isinstance(candidates, list) or len(candidates) < 2:
        raise ValueError("Compare the discovery field with at least one alternative")
    contexts = {}
    for row in candidates:
        if not isinstance(row, dict) or not all(nonempty_text(row.get(key)) for key in (
                "context", "empirical_basis", "social_relations", "empirical_tension",
                "mechanism_test", "material_limits")):
            raise ValueError("Explain the empirical and analytical basis of each field")
        name = normalize(row["context"])
        if not name or name in contexts:
            raise ValueError("Compare distinct empirical fields")
        contexts[name] = event_ids(row, "anchor_event_ids")
    selected = field.get("selected_field")
    if not nonempty_text(selected) or normalize(selected) not in contexts:
        raise ValueError("Select a field from the comparison")
    if not all(nonempty_text(field.get(key)) for key in ("decision_reason", "feasibility")):
        raise ValueError("Record the field decision and preliminary materials check")
    if not discovery <= next(iter(contexts.values())):
        raise ValueError("List the discovery field first and link its discovery events")
    if not observation <= contexts[normalize(selected)]:
        raise ValueError("Link actual field observations to the selected field")
    if normalize(selected) != next(iter(contexts)):
        discovery_sources = set().union(*(events[key] for key in discovery))
        if not any(events[key] - discovery_sources for key in observation - discovery):
            raise ValueError("A field transfer requires a new firsthand event in the selected field")
    screening = exchange["candidate_screening"]
    question = next(row for row in screening["candidates"]
                    if row["question"] == screening["selected_question"])
    if (not nonempty_text(exchange.get("academic_question"))
            or question.get("academic_question") != exchange["academic_question"]
            or not observation <= set(question["event_ids"])):
        raise ValueError("Bind the selected field observations to the existing question pair")


def record_research(work, state, packet):
    """Accept B's jointly developed artifacts through the existing evidence checks."""
    if state.get("research_route") != "B" or state["status"] != "research_exploration":
        raise ValueError("Only a new 6.0B run accepts an autonomous research packet")
    light = light_review(work, state)
    comparison = compare_events(packet["event_packet"])
    exchange = packet["exchange"]
    if state.get("candidate_screening"):
        screening = exchange.get("candidate_screening")
        if isinstance(screening, dict) and screening.get("selected_question") is None and screening.get("candidates") == []:
            events = {}
        else:
            events = firsthand_events(packet["reality"], comparison, packet["event_packet"]["sources"])
        if not screen_candidate_questions(exchange, events):
            write(work / "research_packet.json", packet)
            state.update(status="exploration_closed", research_packet_sha256=digest(packet))
            return
    if not state.get("candidate_screening") and comparison["event_count"] < 2:
        raise ValueError("Compare independent action events before the evidence handoff")
    if light:
        if not all(nonempty_text(exchange.get(key)) for key in
                   ("expectation", "observation", "initial_explanation", "challenge",
                    "candidate_question", "research_actor")):
            raise ValueError("Record the observation, expectation, explanation, alternatives and resulting question")
    else:
        validate_exchange(exchange)
    if not light or state["mode"] == "formal":
        verify_critical(work, exchange)
    if not isinstance(exchange.get("search_focus"), str) or not exchange["search_focus"].strip():
        raise ValueError("State the literature search focus")
    if not light:
        for stage in TASKS:
            check_topic_reasoning(stage, packet["topic_reasoning"].get(stage, {}), {"verdict": "REVISE"})
    if state.get("firsthand_observation"):
        firsthand_events(packet["reality"], comparison, packet["event_packet"]["sources"])
        if not nonempty_text(exchange.get("empirical_comparison")):
            raise ValueError("Explain how the event comparison generated the empirical question before theorizing")
    if state.get("field_selection"):
        validate_field_selection(exchange, events)
    validate_issue_plan(packet["issue_plan"])
    candidate = {**state, "status": "reality"}
    record_reality(work, candidate, packet["reality"])
    comparison.update(run_id=state["run_id"], input_sha256=digest(packet["event_packet"]),
                      exchange_sha256=None, reality_sha256=candidate["reality_sha256"], formal_eligible=False)
    if light:
        comparison.update(exchange_sha256=digest(exchange), interpretation_status="pending_light_review")
    write(work / "event_comparison.json", comparison)
    write(work / "explanation_exchange.json", exchange)
    candidate.update(status="issue_positioning", exchange_sha256=digest(exchange),
                     event_comparison_sha256=digest(comparison))
    record_issue_plan(work, candidate, packet["issue_plan"])
    write(work / "research_packet.json", packet)
    state.update(candidate, research_packet_sha256=digest(packet))


def prepare(work, state):
    status = state["status"]
    light = light_review(work, state)
    if status == "exploration_closed":
        packet = load(work / "research_packet.json")
        if digest(packet) != state["research_packet_sha256"]:
            raise ValueError("Closed research packet changed")
        return {"status": status, "candidate_screening": packet["exchange"]["candidate_screening"]}
    if status == "research_exploration":
        if light:
            firsthand = state.get("firsthand_observation")
            return {"status": status, **({} if firsthand else {"theme": state["theme"]}),
                    "research_route": "B", "review_policy": "light",
                    "source_instruction": FIRSTHAND_OBSERVATION if state.get("firsthand_observation") else PUBLIC_EVENT_SOURCES,
                    **({"candidate_screening_instruction": (
                        "先从同组材料开放探索多个真正不同的解释问题。留意社会关系、规范期待、行动逻辑、"
                        "资源与权力如何形成和改变。材料可以共同启发问题，无须具有同类结果；分别说明各条材料的作用和缺口。"
                        "区分四层：现实疑问用日常语言说清生活中哪里令人困惑；"
                        "核心学术问题用含义明确的学术概念提出需要解释的社会关系、行动机制或理论关系；"
                        "具体研究问题把该问题落实到可观察的经验情境；研究设计另写未来如何比较、取证和检验反例。"
                        "核心学术问题原则上用一句简洁、明确、自然的完整问句。让没读过原帖的人直接知道研究谁或什么关系、"
                        "发生了什么、哪一点需要解释。问句只留理解问题所必需的限定，把操作化定义、观察指标和复杂样本条件留在研究设计。"
                        "保留能准确指认社会关系或机制的学术概念，删去空泛术语、套话和概念堆叠。"
                        "仅把现实疑问换成更正式的措辞，仍未形成核心学术问题。"
                        "具体研究问题同样能独立读懂，以交代经验场景所需的信息为限。以解释价值判断学术性。"
                        "用竞争解释或适用条件说明抽象化增加了什么认识。只换词、扩大范围或排序行动步骤不足以提升问题。"
                        "查文献前按解释价值、理论潜力和可能的反例比较各题；初始材料强弱是线索，正式可比性与证据充分性留到设计评估。"
                        "在 exchange.candidate_screening 填写 candidates、selected_question、comparison_reason。"
                        "每个候选保留 question（具体研究问题）、event_ids、common_basis、mechanism、explanatory_value 和 decision_reason，"
                        "并写 empirical_puzzle（现实疑问）、academic_question（核心学术问题）、design（研究设计）。"
                        "common_basis 说明材料各自怎样启发问题以及能否比较。event_ids 只引用真正提供线索的材料。"
                        "把入选核心学术问题另记为 exchange.academic_question。"
                        "若全部平庸则 selected_question 为 null；无可用观察线索也可提交空 candidates 并说明理由。"
                        "有入选题时 selected_question 与 candidate_question 一致。"
                    )} if state.get("candidate_screening") else {}),
                    **({"field_selection_instruction": FIELD_SELECTION_INSTRUCTION}
                       if state.get("field_selection") else {}),
                    "observation_contract": (
                        "在 reality.sources 为亲历记录标注 kind=firsthand_account，并填写 locator、context、action、result。"
                        "在 event_packet 以 source_id 连接不同事件的当事人自述。"
                        "exchange.empirical_comparison 写明比较怎样生成概念化之前的经验疑问。"
                        if state.get("firsthand_observation") else None),
                    "instruction": (
                        "提交一个 JSON 对象，含 reality、event_packet、exchange、issue_plan。"
                        "reality 含 phenomenon、search_focus、sources；每个来源含 url、kind、supports、limits。"
                        "event_packet 是对象，含 sources（来源 ID 到 URL 的字典）、events（数组）、sensitivity。"
                        "每个事件含 identity（事件 ID，与候选的 event_ids 逐字对应）和 facts，每条事实含 source_id、statement、use、key（布尔值）、status"
                        "（single_account、corroborated、unverified、contradicted 或 inference）。"
                        "exchange 内填写 expectation、observation、initial_explanation、challenge、research_actor、"
                        "candidate_question、search_focus，均为非空文字；challenge 写反例及竞争解释。"
                        "issue_plan 另填 issue、why、object_search、issue_search、theory_search。"
                        + ("正式候选提交独立反诘凭证。" if state["mode"] == "formal" else "")
                    ),
                    "workload": run_mode.research_run(work)["workload"]}
        return {"status": status, "theme": state["theme"], "research_route": "B",
                "requirements": TASKS, "source_instruction": PUBLIC_EVENT_SOURCES,
                "instruction": "自主查证、比较候选、选理论、回看审查意见并重构。成果可反复迭代，各证据及独立反诘须可追溯。",
                "workload": run_mode.research_run(work)["workload"]}
    if status in {"initial", "supplemental"} and state.get("literature_tracks"):
        checkpoint = work / status / "checkpoint.json"
        tracks = state.get("latest_search", {}).get("tracks", {}) if checkpoint.exists() else {}
        if not tracks:
            tracks = {key: {"target": target} for key, target in track_allocation(state, status).items()}
            tracks = {key: dict(row, deficit=row["target"]) for key, row in tracks.items()}
        history = load(checkpoint)["batches"] if checkpoint.exists() else []
        selected = next_track(tracks, history)
        return {"status": status, "tracks": tracks, "next_track": selected,
                "journals": {"zh": POLICY["journals"][:-2], "en": POLICY["journals"][-2:]},
                "initial_requires_theory": status == "initial"}
    final = status == "final_review" or state.get("review_phase") == "final"
    path = work / ("merged_literature.json" if final else "initial/literature_matrix.json")
    theory = work / "initial/theories.json"
    if light and (final or state["mode"] != "formal"):
        task = {"status": status, "theme": state["theme"], "question": state.get("question"),
                "research_route": "B", "review_policy": "light", "research_context": load_research(work, state)}
        if state.get("question_contract"):
            task.update(question_contract=state["question_contract"],
                        evidence_boundary=state.get("evidence_boundary"))
        if final:
            if state["mode"] == "formal":
                task["formal_review_requirements"] = (VERSION / "sociology_review.md").read_text(
                    encoding="utf-8").partition(LIGHT_REVIEW_HEADING)[0].strip()
                task["formal_topic_reasoning_tasks"] = TASKS
            task.update(light_review_questions=LIGHT_QUESTIONS, research_method_options=PATHS,
                        review_instruction=(VERSION / "sociology_review.md").read_text(
                            encoding="utf-8").partition(LIGHT_REVIEW_HEADING)[2].strip(),
                        evidence_sha256=evidence_hash(work, state, path, theory),
                        papers=str(path), theories=str(theory), literature=load(path), theories_context=load(theory))
            if state.get("firsthand_observation"):
                task["light_review_questions"] = (*LIGHT_QUESTIONS, "question_origin")
                task["question_origin_instruction"] = (
                    "独立复查原帖与评论互动、生活情境、行动经过、实际结果及事件独立性。说明共同条件、行动差异或矛盾如何导出问句，"
                    "核对问句是否由既有概念、学科议题、社会热点或新闻框架先行设定。提交 light_review.question_origin，"
                    "含 verdict（action_derived、news_framed 或 insufficient）、conclusion 和 event_ids。"
                    "核对经验疑问、核心学术问题、具体研究问题和设计之间的推导，以及淘汰理由。"
                    "脱离原帖读一次核心学术问句和具体研究问句，判断对象、现象和待解释之处是否清楚。"
                    "核心学术问题原则上是一句完整问句；如操作定义、指标或复杂限定妨碍理解，指出哪些应移入设计。"
                    "辨别核心问句是否只是复述现实疑问，所用学术概念是否准确指向待解释的关系或机制。"
                    "保留有明确分析含义的概念，指出空泛术语、套话和概念堆叠。"
                    "按解释价值评价问题，并在原审查意见中说明表达问题。"
                    "分别判断来源是否真实启发了问题与正式设计材料是否可比、充分；后两项在 material_support 判断。"
                    "来源或生成过程不足时退回修改。"
                )
            if state.get("field_selection"):
                task["field_selection_review_instruction"] = (
                    "通过原 question_origin 和 material_support 复核发现材料的社会学价值、"
                    "核心问句在备选场域是否仍成立、取舍依据、入选场域的真实观察和反例。"
                    "核对研究对象、具体问句、设计和取证范围是否一致。"
                    "区分经验桥梁与目标场域证据，按现有审查出口记录需修订或材料待核。"
                )
        return task
    task = {"status": status, "theme": state["theme"], "question": state.get("question"),
            "existing_v32_tasks": TASKS, "revision_uses_existing_evidence": True}
    if state.get("literature_tracks"):
        task["theory_construction_instruction"] = (
            "为每篇核心文献记录研究问题、理论解释、主要发现、成立条件、解释边界、理论关系和本文用途；"
            "以已核验来源定位。先用上一解释留下的问题引出下一解释，再统一评述并推导分析维度。"
            "维度是待检验的分析工具，经验分析后再确定发现、案例配置和章节。"
        )
    if state.get("question_contract"):
        task["question_contract"] = state["question_contract"]
        task["evidence_boundary"] = state.get("evidence_boundary")
        task["interim_review_contract"] = (
            "按原核心问句评价。分别填写 factual_errors、argument_issues、improvement_suggestions 三个数组，"
            "写明 evidence_boundary。普通困难写入建议。integrity 为 clear、unresolved 或 confirmed_violation，"
            "有真实性或诚信问题时须给具体 integrity_evidence。不得改写核心问题。"
        )
    task["review_scope"] = {
        "preliminary_review": "先审查问题的学术价值；证据可得性尚待检查时，可用 academic_pass 保留该判断，转入研究设计。命题是否成立留待经验分析。",
        "design_review": "审查能否取得真实、可核验且适用的证据；区分待查证据与确认不可得。",
        "final_review": "审查学术增量、经核实的可行性与设计，不要求经验解释已成立。",
    }.get(status, "经验阶段才检验解释成立与否；结论不得超出材料。")
    if state.get("reality_first"):
        task.update(reality_task=REALITY_TASK, research_and_review_task=RESEARCH_TASK)
        if status != "reality":
            task["reality"] = load_reality(work, state)
    if state.get("explanation_first"):
        task["observation_instruction"] = OBSERVATION
        task["critical_instruction"] = "反方质疑解释的前提、找反例与竞争机制，可以提出独立候选题。独立审查另做学术判断与放行。"
        if state.get("exchange_sha256"):
            task["exchange"] = load(work / "explanation_exchange.json")
            task["theory_dialogue_instruction"] = (
                "比较已读文献如何解释当前事件、自主解释与反方机制在何处一致或分歧、"
                "各自尚不能回答什么。再次提出解释与反诘，允许产生独立候选。"
                "说明选择何种社会学视角以及理由，把行动、结构或两者关系落实为可区分机制。"
                "指出何种证据能区分解释；零命中不能证明创新。沿用初查材料及原返修上限。"
            )
    if state.get("issue_search"):
        task["issue_positioning_instruction"] = (
            "先确定社会学议题与学术传统及归属理由；对象层定位近邻，议题层寻找可迁移机制，"
            "理论层查经典原著。新增专业刊说明地位、适配性及出版方，避免为数量扩刊。"
        )
        if state.get("issue_plan_sha256"):
            task["issue_plan"] = issue_plan(work, state)
    if state.get("method_paths"):
        task["research_method_options"] = PATHS
        task["research_method_instruction"] = (
            "先按问题选择方法，可直接选择定性。分别说明三条路径的适用性与材料状况。"
            "定性使用理论框架、命题、案例与材料设计；定量使用假设和统计设计。"
            "量化不可行时检查适用的访谈与网络材料。所有适用路径材料确实不足才归档。"
        )
    if state.get("topic_reasoning_required"):
        task["independent_sociology_review"] = (VERSION / "sociology_review.md").read_text(
            encoding="utf-8").partition(LIGHT_REVIEW_HEADING)[0]
        task["topic_reasoning_instruction"] = (
            "独立正向审查须提交 topic_reasoning，按 opportunity、question、deepening 分别记录 reasoning。"
            "deepening 须记录 change_kind，只有 academic 可作正向判断。依各阶段任务交代概念、情境与理论增量。"
        )
    if state.get("research_route") == "B":
        research = load_research(work, state)
        task.update(research_route="B", research_context=research, review_history=state["history"],
                    research_instruction="继续独立选择论证顺序，比较候选、竞争理论及证据，并逐项回应审查。"
                                         "学术门禁和材料凭证仍须独立通过。")
        if path.is_file() and theory.is_file():
            task.update(literature=load(path), theories_context=load(theory))
    if path.is_file() and theory.is_file():
        task["evidence_sha256"] = evidence_hash(work, state, path, theory)
        task["papers"] = str(path)
        task["theories"] = str(theory)
    return task


def main():
    if sys.argv[1:2] == ["funnel"]:
        from topic_funnel import main as funnel_main
        return funnel_main(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("init", "research", "reality", "exchange", "issue", "initial", "supplemental", "advance", "review", "prepare", "status", "s08"))
    parser.add_argument("run_id")
    parser.add_argument("--mode", choices=("dev", "formal"), default="dev")
    parser.add_argument("--theme")
    parser.add_argument("--research-route", choices=("A", "B"), default="A")
    parser.add_argument("--review-policy", choices=("standard", "light"),
                        help="Select the review policy at init (default: standard)")
    parser.add_argument("--full-paper", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--external-batch", type=Path)
    parser.add_argument("--literature-allocation", type=Path)
    parser.add_argument("--start-writing", action="store_true",
                        help="With s08: immediately hand off frozen topic to default v016 writing pipeline")
    parser.add_argument("--writing-work-dir", type=Path,
                        help="Optional output workspace when using --start-writing")
    args = parser.parse_args()
    if args.start_writing and args.command != "s08":
        parser.error("--start-writing is only accepted with s08")
    if args.writing_work_dir and not args.start_writing:
        parser.error("--writing-work-dir requires --start-writing")
    if args.literature_allocation and args.command != "init":
        parser.error("--literature-allocation is only accepted at init")
    if args.review_policy is not None and args.command != "init":
        parser.error("--review-policy is only accepted at init; subsequent commands use the saved policy")
    if args.external_batch and args.command not in {"initial", "supplemental"}:
        parser.error("--external-batch requires initial or supplemental")
    if args.full_paper and (args.command != "init" or args.mode != "dev"):
        parser.error("--full-paper is only accepted when initializing an experimental run")
    if args.command == "init":
        if not args.theme:
            parser.error("--theme is required")
        print(init(args.run_id, args.mode, args.theme, full_paper=args.full_paper, research_route=args.research_route,
                   review_policy=args.review_policy or "standard",
                   allocation=load(args.literature_allocation) if args.literature_allocation else None))
        return
    base = run_mode.RUNS if args.mode == "dev" else VERSION / "runs_candidate"
    work = (base / args.run_id).resolve()
    if work.parent != base.resolve():
        raise ValueError("Run escapes its namespace")
    manifest = run_mode.verified_run(work) if args.mode == "dev" else None
    state_path = work / "staged_topic.json"
    with job_lock(work):
        state = load(state_path)
        if state["policy_sha256"] != digest(POLICY) or state["mode"] != args.mode or state["run_id"] != args.run_id:
            raise ValueError("Staged policy or run identity changed")
        allocation = state.get("literature_allocation")
        allocation_sha256 = None if allocation is None else run_mode.digest(allocation)
        recorded_manifest = manifest if manifest is not None else load(work / "run_manifest.json")
        if recorded_manifest.get("literature_allocation_sha256") != allocation_sha256:
            raise ValueError("Literature allocation changed after initialization")
        if allocation is not None and manifest is None:
            manifest = run_mode.research_run(work)
        light_review(work, state, manifest)
        result = None
        if args.command in ("initial", "supplemental"):
            if args.external_batch:
                result = search(work, state, args.command, args.resume, external=args.external_batch)
            elif state["mode"] == "dev" and state["status"] == args.command:
                result = advance(work, state)
            else:
                result = search(work, state, args.command, args.resume)
        elif args.command == "advance":
            result = advance(work, state)
        elif args.command == "review":
            review(work, state, load(args.report))
        elif args.command == "research":
            record_research(work, state, load(args.report))
        elif args.command == "reality":
            record_reality(work, state, load(args.report))
        elif args.command == "exchange":
            if state["status"] != "explanation_exchange":
                raise ValueError("Record the exchange after reality and before literature")
            packet = load(args.report)
            validate_exchange(packet)
            if state.get("issue_search"):
                comparison = load(work / "event_comparison.json")
                if comparison["event_count"] < 2 or comparison["reality_sha256"] != state["reality_sha256"]:
                    raise ValueError("Compare independent events before generating candidate questions")
                state["event_comparison_sha256"] = digest(comparison)
            if not isinstance(packet.get("search_focus"), str) or not packet["search_focus"].strip():
                raise ValueError("State the literature search focus")
            write(work / "explanation_exchange.json", packet)
            state["exchange_sha256"] = digest(packet)
            state["status"] = "issue_positioning" if state.get("issue_search") else "initial"
        elif args.command == "issue":
            record_issue_plan(work, state, load(args.report))
        elif args.command == "s08":
            freeze(work, state)
            v016_tools = ROOT / "07_三稿独立写作" / "v016_第16版" / "tools"
            handoff = {
                "default_pipeline": "07_三稿独立写作/v016_第16版",
                "command": f"python socioweave.py write start {args.run_id} --mode {args.mode}",
                "legacy_command": f'python socioweave.py write-legacy status --s08-run "{work}"',
            }
            if args.start_writing:
                if str(v016_tools) not in sys.path:
                    sys.path.insert(0, str(v016_tools))
                from pipeline_b import start_from_topic
                handoff["started"] = start_from_topic(
                    work, mode=args.mode, work_dir=args.writing_work_dir
                )
            result = dict(state, writing_handoff=handoff)
        elif args.command == "prepare":
            result = prepare(work, state)
        if args.command not in {"status", "prepare"}:
            write(state_path, state)
    print(json.dumps(result or state, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
