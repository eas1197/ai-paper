"""Offline intake of a historical S08 and the analysis it authorizes."""
import json
import re
import sys
from pathlib import Path

from runtime import ROOT, file_lock, inside, load, sha, value_hash, verify_locks

CONTROL = ROOT / "00_项目控制"
METHOD06 = ROOT / "06_数据方法与分析/v005_第5版"
CONFIG = CONTROL / "v005_第5版/project_config.json"
sys.path.extend([str(CONTROL / "v009_第9版/tools"), str(METHOD06 / "tools")])
import staged_topic
import qual_materials
from question_binding import binding, artifact_lineage
from framework import analysis_matrix, writing_findings
from method_paths import select_method, verify_material_review


def frozen_source(directory):
    run = Path(directory).resolve()
    names = ("s08_topic.json", "staged_topic.json", "merged_literature.json", "initial/theories.json",
             "reality.json", "event_comparison.json", "explanation_exchange.json", "issue_plan.json")
    freeze, state, literature, theories = (load(inside(run, name)) for name in names[:4])
    final = state["history"][-1]
    method = select_method(final["method_assessment"], final["outcome"])
    evidence_hash = staged_topic.evidence_hash(run, state, inside(run, names[2]), inside(run, names[3]))
    external_topic_review = (freeze["mode"] == "formal" and bool(state.get("literature_tracks"))
                             and state.get("review_policy") == "light")
    if (state["run_id"] != run.name or state["status"] != "frozen" or freeze.get("stage") != "S08"
            or freeze["mode"] != state["mode"] or freeze.get("formal_eligible") is not False
            or freeze.get("scope") != {"dev": "experimental", "formal": "formal_candidate"}[state["mode"]]
            or final["outcome"] != "pass" or final["academic_value"] != "pass"
            or final["data_feasibility"] != "pass"
            or (not external_topic_review and final["model"] != "gpt-6.2-sol")
            or not isinstance(final.get("model"), str) or not final["model"].strip()
            or not final["invocation_id"] or final["invocation_id"] in
            {review["invocation_id"] for review in state["history"][:-1]}
            or freeze["evidence_sha256"] != final["evidence_sha256"] or evidence_hash != freeze["evidence_sha256"]
            or freeze["review_sha256"] != staged_topic.digest(final)
            or any(freeze[key] != final[key] for key in ("question", "design", "research_case"))
            or freeze["question"] != state["question"] or method != freeze["research_method"]
            or method != state["research_method"]):
        raise ValueError("S08、终审或原始证据绑定不一致")
    locks = [file_lock(inside(run, name)) for name in names if inside(run, name).is_file()]
    locks.extend(file_lock(path) for path in staged_topic.verify_external_literature(
        run, state, literature, inside(run, names[3])))
    if freeze["mode"] == "formal" and state.get("literature_tracks"):
        staged_topic.run_mode.research_run(run)
        if state.get("review_policy") == "light":
            locks.extend(file_lock(path) for report in state["history"]
                         for path in staged_topic.verified_topic_review_files(run, report))
    if method["path"] != "quantitative":
        decision = final["method_assessment"]["paths"][method["path"]]
        verify_material_review(run, method["path"], decision, freeze["question"])
        preliminary = inside(run, Path("qualitative") / decision["search_attempt"])
        receipt = load(inside(preliminary, "material_receipt.json"))
        locks.extend(file_lock(inside(preliminary, name)) for name in
                     ("conversion.json", "material_receipt.json", "response.json"))
        locks.extend(file_lock(path) for path in qual_materials.source_receipt_files(preliminary, receipt))
        budget_file = inside(run, "run_manifest.json")
        budget = load(inside(run, "run_manifest.json"))["workload"]["11"]["native_search_actions"]
        replay = qual_materials.read_materials(preliminary, budget)
        if any(receipt[key] != value for key, value in replay.items()):
            raise ValueError("原 06 初步材料与原生检索记录不一致")
        locks.append(file_lock(budget_file))
    if verify_locks(locks):
        raise ValueError("读取期间 S08 证据发生变化")
    return run, freeze, final, literature, theories, locks


def main_language():
    config = load(CONFIG)
    writing = config["writing"]
    profile_path = inside(ROOT, writing["language_style"]["profile_path"])
    profile = load(profile_path)
    resource = inside(ROOT, config["shared_resources"]["resource_manifests"]["03"])
    snapshot = load(resource)
    registered = {inside(ROOT, row["path"]): row["sha256"] for row in snapshot["files"]}
    resources = {"profile": {"path": str(profile_path), "sha256": writing["language_style"]["profile_sha256"]},
                 **{name: profile[name] for name in ("guide", "examples", "application")}}
    locks = [file_lock(resource), file_lock(CONFIG)]
    for item in resources.values():
        path = inside(ROOT, item["path"])
        if sha(path) != item["sha256"] or registered.get(path) != item["sha256"]:
            raise ValueError(f"main 语言资源哈希校验失败：{path.name}")
        locks.append(file_lock(path))
    return {"profile_id": profile["profile_id"], "resources": resources, "style_ids": profile["style_ids"],
            "snapshot_status": snapshot["status"]}, locks


def reviewed_plan(run, status_file, locks):
    status = load(status_file)
    if status["status"] != "reviewed_plan":
        raise ValueError("3.x research and writing plan have not passed independent review")
    plan = inside(run, status["plan"])
    packet_file = inside(run, plan.parent / "plan_input.json")
    review_file = inside(run, plan.parent / "writing_plan_review_request.json")
    packet, review = load(packet_file), load(review_file)
    matrix = inside(run, packet["analysis_matrix"])
    contract = binding(run, matrix.parent)
    from question_binding import require_current_theory
    require_current_theory(run, matrix.parent)
    record = status["review"]
    disposition = record["answer"].get("writing_readiness")
    assessed = False
    readiness_file = status_file.parent / "writing_readiness.json"
    if status_file.name == "writing_readiness.json":
        assessment = status
        if (assessment.get("plan_sha256") != sha(plan)
                or assessment.get("response_sha256") != record["response_sha256"]):
            raise ValueError("Writing readiness assessment does not bind the original decision")
        disposition = assessment["disposition"]
        assessed = True

    if disposition is not None:
        from resume_writing import development_tasks
        stage_tasks = development_tasks(packet, record["answer"], disposition)
    else:
        stage_tasks = None
    spent = status["revisions"]
    if type(spent) is not int or not 0 <= spent <= 2:
        raise ValueError("3.x academic revision balance is invalid")
    if (status["plan_sha256"] != sha(plan) or review["plan_sha256"] != sha(plan)
            or review["input_sha256"] != staged_topic.run_mode.digest(packet)
            or review["analysis_matrix_sha256"] != sha(matrix)
            or (not assessed and (review["review_status"] != record["answer"]["decision"]
                                  or review["independent_review"] != record))
            or (stage_tasks is None and record["answer"]["decision"] != "pass")
            or not record["answer"]["reason"].strip()
            or packet["question_binding"] != contract or review["question_binding"] != contract
            or load(matrix)["question_binding"] != contract):
        raise ValueError("3.x writing plan, matrix or independent review changed")
    area = plan.parent.parent
    candidates = [item for item in area.glob("plan_review_*/attempt_*/validated.json") if load(item) == record]
    if len(candidates) != 1:
        raise ValueError("3.x writing plan lacks a unique independent review receipt")
    receipt_dir = candidates[0].parent
    request = load(inside(run, receipt_dir / "request.json"))
    response = inside(run, receipt_dir / "response.json")
    paths = [status_file, plan, packet_file, review_file, matrix, candidates[0], response,
             receipt_dir / "request.json"]
    local = receipt_dir.parent.name == "plan_review_local"
    compact = request["inputs"].get("context_contract") == "writing_compact_v1"
    if local:
        from local_plan_revision import build_recheck, merge, verify_plan_checkpoint, verify_native

        lineage = verify_plan_checkpoint(area)
        configuration = inside(run, area / "local_plan_revision.json")
        settings = load(configuration)
        base = load(area / "draft_1/plan_input.json")
        revision_candidates = list((area / "plan_local_revision").glob("attempt_*/validated.json"))
        matches = []
        for validation in revision_candidates:
            candidate_record = load(validation)
            if "provider_receipt_sha256" in candidate_record:
                from provider_receipts import external_receipt

                rev_receipt = inside(run, validation.parent / "provider_receipt.json")
                rev_external, rev_prompt, rev_response = external_receipt(validation.parent, "writing_plan")
                revision_request = load(inside(run, validation.parent / "request.json"))
                if (rev_prompt != inside(run, validation.parent / "request.json")
                        or sha(rev_receipt) != candidate_record["provider_receipt_sha256"]
                        or rev_external["model"] != candidate_record["model"]
                        or revision_request["model"] != candidate_record["model"]
                        or rev_external["invocation_id"] != candidate_record["thread_id"]
                        or load(rev_response) != candidate_record["answer"]
                        or sha(rev_response) != candidate_record["response_sha256"]):
                    raise ValueError("Local plan revision lacks matching external evidence")
                revision_record = candidate_record
                rev_files = ("request.json", "response.json", "provider_receipt.json")
            else:
                revision_request, revision_record = verify_native(validation.parent)
                rev_files = ("request.json", "response.json", "login.json", "events.jsonl")
            preview = settings["request"]
            if revision_request["inputs"] != {key: value for key, value in preview.items() if key != "instruction"}:
                continue
            revised, impact = merge(base, preview, revision_record["answer"])
            if revised == packet:
                matches.append((validation, impact, revision_record, rev_files))
        if len(matches) != 1:
            raise ValueError("Local plan lacks a unique validated revision invocation")
        validation, impact, revision_record, rev_files = matches[0]
        expected = build_recheck(base, packet, settings["request"], impact)
        expected.pop("instruction")
        expected.update(plan_sha256=sha(plan), archived_lineage=lineage)
        if (settings["lineage"] != lineage or review.get("archived_lineage") != lineage
                or review.get("impact") != impact or request["inputs"] != expected
                or request["model"] != record["model"]
                or load(response) != record["answer"] or sha(response) != record["response_sha256"]
                or record["thread_id"] in {revision_record["thread_id"], lineage["generation_invocation"],
                                           lineage["review_invocation"]}):
            raise ValueError("Independent local review differs from the merged revision")
        paths.extend([configuration, validation, *(validation.parent / name for name in rev_files)])
        for relative in ("draft_1/plan_input.json", "draft_1/论文写作方案.md",
                         "draft_1/writing_plan_review_request.json"):
            paths.append(inside(run, area / relative))
        for attempt in ("plan_1/attempt_002", "plan_review_1/attempt_001"):
            paths.extend(inside(run, area / attempt / name) for name in
                         ("request.json", "response.json", "validated.json", "login.json", "events.jsonl"))
    else:
        if (request["model"] != record["model"]
                or request["inputs"]["question_binding"] != contract
                or request["inputs"]["matrix"] != load(matrix)
                or request["inputs"]["plan_sha256"] != sha(plan)
                or (not compact and request["inputs"]["plan"] != plan.read_text(encoding="utf-8"))
                or load(response) != record["answer"] or sha(response) != record["response_sha256"]):
            raise ValueError("3.x independent plan review differs from the frozen request")
        if packet.get("plan_contract") == "progressive_v2" and (
                request["inputs"].get("plan_input") != packet
                or request["inputs"].get("plan_input_sha256") != staged_topic.run_mode.digest(packet)):
            raise ValueError("Independent review must include the complete plan and core reading records")
    if "provider_receipt_sha256" in record:
        from provider_receipts import external_receipt

        receipt_file = inside(run, receipt_dir / "provider_receipt.json")
        external, prompt, _ = external_receipt(receipt_dir, "writing_plan_review")
        if (prompt != inside(run, receipt_dir / "request.json")
                or sha(receipt_file) != record["provider_receipt_sha256"]
                or external["model"] != record["model"] or external["invocation_id"] != record["thread_id"]):
            raise ValueError("3.x independent plan review lacks matching external evidence")
        paths.append(receipt_file)
    else:
        events_file = inside(run, receipt_dir / "events.jsonl")
        login = inside(run, receipt_dir / "login.json")
        events = [json.loads(line) for line in events_file.read_text(encoding="utf-8").splitlines()]
        if (record["model"] != "gpt-6.2-sol" or not load(login)["chatgpt"]
                or [row["thread_id"] for row in events if row["type"] == "thread.started"] != [record["thread_id"]]
                or not any(row["type"] == "turn.completed" for row in events)):
            raise ValueError("3.x independent plan review lacks matching native evidence")
        paths.extend([events_file, login])
    for entry in artifact_lineage(run, matrix.parent):
        folder = inside(run, entry["receipt_path"]).parent
        entry_receipt = load(folder / "material_receipt.json")
        paths.extend(folder / name for name in ("framework.json", "material_receipt.json",
                                                "conversion.json", "response.json"))
        paths.extend(qual_materials.source_receipt_files(folder, entry_receipt))
    if packet.get("plan_contract") == "progressive_v2":
        framework = load(matrix.parent / "framework.json")
        reviewed_framework = dict(request["inputs"].get("framework", {}))
        if compact:
            for key in ("core_readings", "review_paths", "review_synthesis"):
                if key not in reviewed_framework and key in packet:
                    reviewed_framework[key] = packet[key]
        if not local and (reviewed_framework != framework
                or request["inputs"].get("literature") != load(run / "merged_literature.json")
                or request["inputs"].get("theories") != load(run / "initial/theories.json")
                or any(packet[key] != framework[key] for key in ("core_readings", "review_paths", "review_synthesis"))):
            raise ValueError("Independent plan review differs from the approved theory or source records")
        from provider_receipts import external_receipt
        lineage = artifact_lineage(run, matrix.parent)
        theory_dir = next(inside(run, entry["receipt_path"]).parent / "theory_review"
                          for entry in lineage
                          if (inside(run, entry["receipt_path"]).parent / "theory_review").is_dir())
        theory_record, theory_request, theory_response = external_receipt(theory_dir, "theory_review")
        expected_theory_review = {
            "receipt": theory_record, "request": load(theory_request), "response": load(theory_response)}
        actual_theory_review = request["inputs"].get("theory_review")
        if compact and actual_theory_review and "original_request_sha256" in actual_theory_review:
            from question_binding import evidence_digest

            original = expected_theory_review["request"]
            expected_theory_review["original_request_sha256"] = evidence_digest(original)
            expected_theory_review["request"] = {
                key: value for key, value in original.items()
                if (reviewed_framework if key == "framework" else request["inputs"].get(key)) != value
            }
        if not local and actual_theory_review != expected_theory_review:
            raise ValueError("Independent plan review lacks the actual theory approval")
        paths.extend((theory_dir / "provider_receipt.json", theory_request, theory_response))
        paths.extend(inside(run, claim["body_evidence"]["snapshot"])
                     for note in framework["core_readings"].values() for claim in note["claims"]
                     if claim.get("reading") == "relevant_body")
    locks.extend(file_lock(inside(run, path)) for path in paths)
    if stage_tasks:
        packet = dict(packet, development_tasks=stage_tasks)
    return matrix, packet, record, spent


def qualitative(source, attempt, writing_attempt=None):
    run, freeze, final, literature, theories, locks = source
    if not re.fullmatch(r"attempt_[0-9]{3}", attempt):
        raise ValueError("分析批次必须为 attempt_NNN")
    method = freeze["research_method"]["path"]
    decision = final["method_assessment"]["paths"][method]
    preliminary = load(inside(run, f"qualitative/{decision['search_attempt']}/material_receipt.json"))
    conversion = load(inside(run, f"qualitative/{decision['search_attempt']}/conversion.json"))
    folder = inside(run, f"qualitative_framework/{attempt}")
    if writing_attempt and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", writing_attempt):
        raise ValueError("Invalid writing attempt ID")
    status_file = inside(run, f"writing_attempts/{writing_attempt}/status.json"
                         if writing_attempt else "autonomous_writing_status.json")
    if writing_attempt and (status_file.parent / "writing_readiness.json").is_file():
        status_file = inside(run, status_file.parent / "writing_readiness.json")
    plan_required = writing_attempt or load(run / "staged_topic.json").get("topic_reasoning_required")
    plan = None
    if status_file.is_file() and (load(status_file)["status"] == "reviewed_plan"
                                  or (writing_attempt and (status_file.parent / "writing_readiness.json").is_file())):
        matrix_file, plan, plan_review, spent = reviewed_plan(run, status_file, locks)
        folder = matrix_file.parent
    receipt_hint = load(folder / "material_receipt.json") if (folder / "material_receipt.json").is_file() else {}
    events_name = "external_materials.json" if receipt_hint.get("engine") == "external_snapshot_v1" else "events.jsonl"
    required = ("framework.json", "conversion.json", "material_receipt.json", events_name,
                "response.json", "analysis_matrix.json", "matrix_review.json")
    if plan is not None:
        required = required[:-2]
    files = {name: inside(folder, name) for name in required}
    missing = [name for name, path in files.items() if not path.is_file()]
    if plan_required and plan is None:
        missing.append("3.x independently reviewed writing plan")
    base = {"run_id": run.name, "method": method, "scope": freeze["scope"], "formal_eligible": False,
            "material_count": len(preliminary["materials"]), "analysis_directory": str(folder)}
    if missing:
        return dict(base, status="needs_review", missing=missing), None
    framework, directed_conversion, receipt = (
        load(files[name]) for name in ("framework.json", "conversion.json", "material_receipt.json"))
    matrix = load(matrix_file if plan else files["analysis_matrix.json"])
    review = (dict(decision="pass", reviewer=plan_review["model"], invocation_id=plan_review["thread_id"],
                   reason=plan_review["answer"]["reason"]) if plan else load(files["matrix_review.json"]))
    budget = load(inside(run, "run_manifest.json"))["workload"]["11"]["native_search_actions"]
    replay = qual_materials.read_materials(folder, budget) if not plan or not receipt.get("parent_attempt") else {}
    if receipt.get("reused_preliminary"):
        qual_materials.verify_reused_preliminary(run, folder)
        conversion = directed_conversion
    if (directed_conversion != conversion or framework["core_question"] != conversion["core_question"]
            or receipt["run_id"] != run.name or receipt["conversion_sha256"] != staged_topic.digest(conversion)
            or receipt["preliminary_sha256"] != staged_topic.digest(preliminary)
            or receipt.get("formal_eligible") is not False
            or any(receipt[key] != value for key, value in replay.items())
            or {key: value for key, value in matrix.items() if key != "question_binding"}
            != analysis_matrix(framework, receipt, matrix["rows"])):
        raise ValueError("原 06 矩阵、框架或采集凭证不一致")
    findings = [row for row in matrix["rows"] if row["status"] == "tentative"
                and any(ref["relation"] != "context" for ref in row["evidence"])]
    if not findings:
        raise ValueError("矩阵缺少可定位经验材料支持的主要发现")
    topic = load(run / "staged_topic.json")
    prior = [r["invocation_id"] for r in topic["history"]]
    if topic.get("research_route") == "B":
        exchange_file = inside(run, "explanation_exchange.json")
        exchange = load(exchange_file)
        if staged_topic.digest(exchange) != topic["exchange_sha256"]:
            raise ValueError("Critical exchange changed")
        if staged_topic.verify_external_critical(run, exchange):
            from provider_receipts import external_receipt

            critical_file = inside(run, exchange["critical_receipt"]["provider_receipt"])
            _, prompt, response = external_receipt(critical_file.parent, "critical")
            locks.extend(file_lock(path) for path in (exchange_file, critical_file, prompt, response))
        prior.extend(exchange[key] for key in ("research_actor", "critical_actor") if exchange.get(key))
    if (review["decision"] != "pass" or (not plan and review["reviewer"] != "gpt-6.2-sol")
            or not review["invocation_id"] or review["invocation_id"] in
            set(prior)
            or (not plan and review["matrix_sha256"] != sha(files["analysis_matrix.json"]))
            or not review["reason"].strip()):
        raise ValueError("矩阵缺少独立通过记录或记录未绑定当前矩阵")
    language, language_locks = main_language()
    writing_policy = load(inside(run, "run_manifest.json")).get("workload", {}).get("07", {})
    requirements = Path(__file__).resolve().parents[1] / "templates/文字要求.md"
    language_locks.append(file_lock(requirements))
    task = dict(base, research_question=freeze["question"], design=freeze["design"],
                research_case=freeze["research_case"], language_style=language, matrix=matrix,
                framework=framework, writing_requirements=requirements.read_text(encoding="utf-8-sig"),
                writing_budget=writing_policy,
                findings=findings, materials=receipt["materials"], matrix_review=review,
                research_findings=writing_findings(matrix),
                prior_invocations=prior,
                literature=literature, theories=theories,
                front_matter={"title": "明确研究对象与核心关系", "abstract": "问题、资料方法、发现和理论意义与正文一致", "keywords": "4—6个"},
                sections=[
                    {"section": "问题的提出", "task": "从真实事件与问题出发，明确研究对象和核心问题。"},
                    {"section": "文献回顾", "task": "比较近邻研究解释、差异和未回答的问题，区分摘要与全文证据。"},
                    {"section": "理论分析框架", "task": "使用冻结框架，说明核心概念、维度推演与命题，区分理论主张和经验发现。"},
                    {"section": "资料与方法", "task": "说明文本选取、比较单位、编码维度、来源和访问边界。"},
                    {"section": "经验发现", "task": "按矩阵维度展开比较。每项主张引用材料 ID 并保留定位，呈现反例和其他解释。"},
                    {"section": "讨论与结论", "task": "回应命题，说明适用边界、未解决问题和替代解释。区分规则文本与实际行为。"},
                ],
                end_matter={"references": "仅列正文实际使用且可核验的来源", "appendix": "材料定位、编码与主张证据台账"},
                input_files=locks + language_locks + [file_lock(path) for path in files.values()]
                + [file_lock(Path(__file__)),
                   file_lock(Path(__file__).with_name("qualitative07.py")),
                   file_lock(Path(__file__).with_name("stage07.py"))])
    if plan:
        task["reviewed_writing_plan"] = plan
        reviewed_path = inside(run, load(status_file)["plan"])
        plan_metadata = load(reviewed_path.parent / "writing_plan_review_request.json")
        if "length_plan" in plan_metadata:
            from length07 import qualitative_length
            target = plan.get("body_length_target")
            formal = plan_metadata["length_plan"].get("policy") == "formal_13000_15000"
            expected = dict(qualitative_length(plan, 14000 if target is None else target, formal=formal),
                            enforced=formal or target is not None)
            if formal:
                expected["policy"] = "formal_13000_15000"
            if expected != plan_metadata["length_plan"]:
                raise ValueError("篇幅规划与已通过的章节任务不一致")
            task["length_plan"] = expected
        if plan.get("plan_contract") in {"progressive", "progressive_v2"}:
            task["sections"] = [
                {**chapter, "section": chapter["title"],
                 "dimension_ids": chapter.get("dimension_ids", []),
                 "subsections": chapter["sections"],
                 **({"development_tasks": plan["development_tasks"][chapter["id"]]}
                    if chapter["id"] in plan.get("development_tasks", {}) else {}),
                 "matrix_results": bool(chapter.get("dimension_ids")) or chapter["id"] == "conclusion"}
                for chapter in plan["chapters"]
            ]
            task["progressive_structure"] = True
        task["writing_budget"]["revisions"] = (writing_policy["revisions"] if writing_attempt
                                               else min(writing_policy["revisions"], max(0, 2 - spent)))
    if verify_locks(task["input_files"]):
        raise ValueError("准备期间定性写作输入发生变化")
    return dict(base, status="ready", pack_id=value_hash(task)), task
