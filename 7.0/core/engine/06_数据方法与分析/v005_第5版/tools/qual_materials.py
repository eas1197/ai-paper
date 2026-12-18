"""Bounded discovery of qualitative materials using the existing Codex native CLI."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "04_议题文献与现实/v012_第12版/tools"),
                str(ROOT / "00_项目控制/v007_第7版/tools"),
                str(ROOT / "00_项目控制/v009_第9版/tools"),
                str(ROOT / "07_三稿独立写作/v015_第15版/tools")]
from event_protocol import EVERYDAY_ACCOUNTS, PUBLIC_EVENT_SOURCES, traceable_source
from method_paths import select_method, verify_material_review
from native_library import registry
from run_mode import research_run

registry()
from codex_literature import EXTERNAL_ENGINE, cli_executable, evidence, invoke, url_event, web_url
from collect_common import digest, load, sha, write
from provider_receipts import contained
from abstract_acquisition import job_lock
from framework import analysis_matrix, validate_framework, validate_theory_basis

KINDS = {"actor_statement", "reporter_account", "official_rule", "documented_action", "researcher_inference"}
PATHS = {"secondary_interviews", "online_qualitative"}
FIELDS = ("url", "date", "subject", "context", "kind", "path", "locator", "relation", "limits", "access")


def schema(*, firsthand=False):
    item = {"type": "object", "required": list(FIELDS), "additionalProperties": False,
            "properties": {key: {"type": "string"} for key in FIELDS}}
    item["properties"]["kind"]["enum"] = sorted(KINDS - {"researcher_inference"})
    item["properties"]["path"]["enum"] = sorted(PATHS)
    if firsthand:
        for key in ("action", "result"):
            item["required"].append(key)
            item["properties"][key] = {"type": "string"}
    return {"type": "object", "required": ["materials", "search_notes", "gaps"],
            "additionalProperties": False, "properties": {
                "materials": {"type": "array", "items": item},
                "search_notes": {"type": "array", "items": {"type": "string"}},
                "gaps": {"type": "array", "items": {"type": "string"}},
            }}


def validate_conversion(packet):
    keys = ("core_question", "prior_question", "new_question", "theoretical_concern",
            "reason_for_conversion", "framework", "literature", "context")
    if any(not isinstance(packet.get(key), str) or not packet[key].strip() for key in keys):
        raise ValueError("Record continuity of the question, theory, framework and prior literature")
    if packet["prior_question"].strip() == packet["new_question"].strip():
        raise ValueError("State the method-specific qualitative question")


def _material_url(url):
    if not isinstance(url, str):
        return None
    canonical = web_url(url)
    if canonical:
        return canonical
    if traceable_source(url):
        return url.strip()
    return None


def _material_event(url, trace):
    canonical = _material_url(url)
    if not canonical:
        return None
    if canonical.startswith("https://"):
        return url_event(url, trace)
    return next(
        (event["id"] for event in reversed(trace)
         if any(_material_url(row.get("url")) == canonical for row in event.get("results", []))),
        None,
    )


def external_materials_batch(path, archive=None):
    data = load(path)
    if (not isinstance(data, dict)
            or any(not isinstance(data.get(k), list) for k in ("materials", "search_notes", "gaps", "snapshots"))
            or not data["snapshots"]
            or not all(isinstance(row, dict) for k in ("materials", "snapshots") for row in data[k])
            or not all(isinstance(note, str) for k in ("search_notes", "gaps") for note in data[k])):
        raise ValueError("Invalid external qualitative materials batch shape")
    trace = []
    seen = set()
    for item in data["snapshots"]:
        url = item["url"]
        parsed = urlsplit(url)
        snapshot = contained(path.parent, item["file"])
        canonical = _material_url(url)
        if (parsed.username is not None or not canonical
                or canonical in seen or sha(snapshot) != item["sha256"]):
            raise ValueError("Invalid, duplicate or changed qualitative web snapshot")
        seen.add(canonical)
        snippet = snapshot.read_text(encoding="utf-8-sig")
        if not snippet.strip():
            raise ValueError("Empty qualitative web snapshot")
        if archive is not None:
            destination = archive / snapshot.relative_to(path.parent.resolve())
            if destination.name in {"external_materials.json", "response.json", "material_receipt.json",
                                    "conversion.json", "framework.json"}:
                raise ValueError("Snapshot conflicts with qualitative receipt files")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(snapshot, destination)
        trace.append({"id": digest(item), "results": [{"url": url, "snippet": snippet}]})
    return data, trace


def source_receipt_files(folder, receipt):
    folder = Path(folder)
    if receipt.get("engine") == EXTERNAL_ENGINE:
        manifest = contained(folder, "external_materials.json")
        if sha(manifest) != receipt.get("events_sha256"):
            raise ValueError("External qualitative materials manifest changed")
        return [manifest, *(contained(folder, row["file"]) for row in load(manifest)["snapshots"])]
    return [contained(folder, "events.jsonl")]


def read_materials(folder, budget):
    external_manifest = folder / "external_materials.json"
    if external_manifest.is_file():
        data, trace = external_materials_batch(external_manifest)
        if not trace or len(trace) > budget:
            raise ValueError("Missing external snapshot receipts or event budget exceeded")
        result = load(folder / "response.json")
        expected = {k: data[k] for k in ("materials", "search_notes", "gaps")}
        if result != expected:
            raise ValueError("External qualitative response differs from archived manifest")
        events_file = external_manifest
        extra = {"engine": EXTERNAL_ENGINE}
    else:
        events_file = folder / "events.jsonl"
        trace = evidence(events_file)
        if not trace or len(trace) > budget:
            raise ValueError("Missing native search receipts or event budget exceeded")
        result = load(folder / "response.json")
        extra = {}
    candidates, excluded = [], []
    for row in result["materials"]:
        event = _material_event(row["url"], trace)
        if (not event or row.get("kind") not in KINDS - {"researcher_inference"}
                or row.get("path") not in PATHS
                or any(not row.get(key, "").strip() for key in FIELDS)):
            excluded.append({"url": row.get("url"), "reason": "receipt or context incomplete"})
            continue
        candidates.append(dict(row, event_id=event, material_id=digest(row)[:16]))
    return {"status": "pending_independent_review", "events_sha256": sha(events_file),
            "response_sha256": sha(folder / "response.json"), "tool_events": len(trace),
            "materials": candidates, "excluded": excluded, "notes": result["search_notes"], "gaps": result["gaps"],
            **extra}


def record_review(work, folder, report):
    packet = load(folder / "conversion.json")
    if (report.get("model") != "gpt-6.2-sol" or not report.get("invocation_id")
            or not report.get("reason") or report.get("conversion_sha256") != digest(packet)
            or report.get("academic_value") != "pass"):
        raise ValueError("An independent review must bind and support the converted question")
    outcome = report["outcome"]
    if outcome not in {"pass", "missing_data", "materials_pending"}:
        raise ValueError("Record academic revisions in S07")
    assessment = report["method_assessment"]
    path = select_method(assessment, outcome)
    question = report.get("reviewed_question", packet["new_question"])
    if outcome == "pass" and (not path or path["path"] not in PATHS or not question.strip()
                              or not report.get("review_scope")):
        raise ValueError("A qualitative approval must state its reviewed question and inference scope")
    for name in sorted(PATHS):
        decision = assessment["paths"][name]
        if decision["status"] in {"ready", "missing"} and decision.get("search_attempt") != folder.name:
            raise ValueError("Companion review must match this attempt")
        verify_material_review(work, name, decision, question if decision["status"] == "ready"
                               else packet["new_question"])
    status = {"pass": "qualitative_design_ready", "missing_data": "materials_insufficient",
              "materials_pending": "materials_pending"}[outcome]
    output = folder / "review.json"
    if output.exists():
        raise FileExistsError("Keep the recorded independent review")
    write(output, {**report, "status": status, "selected_method": path, "core_question": packet["core_question"],
                   "formal_eligible": False})
    return status


def verify_reused_preliminary(work, directory):
    """Independently replay unchanged source files before reusing evidence for analysis."""
    receipt = load(directory / "material_receipt.json")
    attempt = receipt["reused_preliminary"]
    if not re.fullmatch(r"attempt_[0-9]{3}", attempt):
        raise ValueError("Invalid preliminary evidence origin")
    source = work / "qualitative" / attempt
    original = load(source / "material_receipt.json")
    conversion = load(directory / "conversion.json")
    frozen = load(work / "s08_topic.json")
    contract = frozen["question_contract"]
    manifest = research_run(work)
    raw = "external_materials.json" if original.get("engine") == EXTERNAL_ENGINE else "events.jsonl"
    replay = read_materials(source, manifest["workload"]["11"]["native_search_actions"])
    if (original["run_id"] != work.name
            or original["conversion_sha256"] != digest(load(source / "conversion.json"))
            or any(original.get(key) != value for key, value in replay.items())
            or receipt["preliminary_sha256"] != digest(original)
            or any(receipt.get(key) != value for key, value in replay.items())
            or any(sha(directory / name) != sha(source / name) for name in (raw, "response.json"))
            or conversion["core_question"] != contract["core_question"]
            or conversion["new_question"] != contract["empirical_question"]):
        raise ValueError("Reused materials must preserve their original receipts and current question")
    return original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev-run", "--run", type=Path, required=True)
    parser.add_argument("--attempt", required=True)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--conversion", type=Path)
    operation.add_argument("--review", type=Path)
    operation.add_argument("--matrix", type=Path)
    parser.add_argument("--framework", type=Path)
    parser.add_argument("--theory-review", type=Path)
    parser.add_argument("--external-materials", type=Path,
                        help="Ingest verified external qualitative materials and archived webpage snapshots")
    parser.add_argument("--revises-attempt", help="Prior directed attempt superseded after new theory review")
    parser.add_argument("--event-focus", action="store_true")
    parser.add_argument("--preliminary-attempt", default="attempt_001")
    parser.add_argument("--framework-revision", type=Path,
                        help="Build a revised matrix from existing material; supply framework and reason")
    args = parser.parse_args()
    if ((args.framework and not args.conversion) or (args.framework_revision and not args.matrix)
            or (args.external_materials and not args.conversion)
            or (args.revises_attempt and (not args.framework or not args.theory_review))):
        parser.error("Framework collection requires --conversion; revision requires --matrix")
    manifest = research_run(args.dev_run)
    if not all(re.fullmatch(r"attempt_[0-9]{3}", value)
               for value in (args.attempt, args.preliminary_attempt)):
        parser.error("Use a numbered qualitative search attempt")
    area = args.dev_run / ("qualitative_framework" if args.framework or args.matrix else "qualitative")
    folder = area / args.attempt
    if args.matrix:
        framework = load(folder / "framework.json")
        receipt = load(folder / "material_receipt.json")
        events_name = "external_materials.json" if receipt.get("engine") == EXTERNAL_ENGINE else "events.jsonl"
        if (sha(folder / events_name) != receipt["events_sha256"]
                or sha(folder / "response.json") != receipt["response_sha256"]):
            raise ValueError("Original collection receipts changed")
        suffix = ""
        if args.framework_revision:
            if len(list(folder.glob("analysis_matrix_*.json"))) >= 2:
                raise ValueError("Framework revision limit reached")
            revision = load(args.framework_revision)
            revised = revision["framework"]
            if (revision.get("prior_framework_sha256") != receipt["framework_sha256"]
                    or not isinstance(revision.get("reason"), str) or not revision["reason"].strip()
                    or revised.get("core_question") != framework["core_question"]):
                raise ValueError("Bind the revision to the source framework and explain the material-led change")
            if load(args.dev_run / "staged_topic.json").get("literature_tracks"):
                from question_binding import theory_content
                if theory_content(revised) != theory_content(framework):
                    raise ValueError("Substantive theory revision requires a newly reviewed framework and collection attempt")
            suffix = f"_{digest(revised)[:12]}"
            result = analysis_matrix(revised, dict(receipt, framework_sha256=digest(revised)), load(args.matrix))
            result.update(prior_framework_sha256=digest(framework), revision_reason=revision["reason"],
                          collection_sha256=digest(receipt))
        else:
            result = analysis_matrix(framework, receipt, load(args.matrix))
        out = folder / f"analysis_matrix{suffix}.json"
        if out.exists():
            raise FileExistsError("Preserve the existing matrix")
        if args.framework_revision:
            write(folder / f"framework{suffix}.json", revised)
        write(out, result)
        print(out)
        return
    if args.review:
        with job_lock(area):
            print(record_review(args.dev_run, folder, load(args.review)))
        return
    packet = load(args.conversion)
    validate_conversion(packet)
    firsthand = manifest.get("firsthand_observation")
    framework = load(args.framework) if args.framework else None
    revision_link = {}
    if args.revises_attempt:
        from question_binding import artifact_lineage, binding, theory_content
        if not re.fullmatch(r"attempt_[0-9]{3}", args.revises_attempt) or args.revises_attempt >= args.attempt:
            raise ValueError("Theory revision requires an earlier numbered collection attempt")
        previous = area / args.revises_attempt
        prior = binding(args.dev_run, previous)
        prior_framework = load(previous / "framework.json")
        if (prior["core_question"] != framework["core_question"] or theory_content(prior_framework) == theory_content(framework)
                or not (previous / "analysis_matrix.json").is_file()):
            raise ValueError("A theory revision needs a substantive change and its earlier matrix")
        lineage = artifact_lineage(args.dev_run, previous)
        revisions = sum(entry.get("revises_attempt") is not None for entry in lineage)
        if revisions >= min(2, manifest["workload"]["07"]["revisions"]):
            raise ValueError("Shared academic revision budget exhausted")
        revision_link = {"revises_attempt": previous.name, "revises_receipt_sha256": sha(previous / "material_receipt.json"),
                         "revision_source_matrix_sha256": sha(previous / "analysis_matrix.json")}
    if framework:
        validate_framework(framework)
        topic = load(args.dev_run / "staged_topic.json")
        if topic.get("literature_tracks"):
            literature = load(args.dev_run / "merged_literature.json")
            validate_theory_basis(framework, literature, load(args.dev_run / "initial/theories.json"), work=args.dev_run)
            if not args.theory_review:
                parser.error("Directed collection requires --theory-review")
            from provider_receipts import external_receipt
            from question_binding import theory_review_request
            record, request, response = external_receipt(args.theory_review, "theory_review")
            judgment = load(response)
            prior_theory = (load(previous / "theory_review/provider_receipt.json")["invocation_id"]
                            if revision_link else None)
            if (record["invocation_id"] == prior_theory or load(request) != theory_review_request(args.dev_run, framework)
                    or judgment.get("decision") != "pass" or not str(judgment.get("reason", "")).strip()
                    or record["invocation_id"] in {item["invocation_id"] for item in topic["history"]}):
                raise ValueError("Theory review must independently bind the framework and literature")
        first = args.dev_run / "qualitative" / args.preliminary_attempt
        initial = load(first / "material_receipt.json")
        initial_events = "external_materials.json" if initial.get("engine") == EXTERNAL_ENGINE else "events.jsonl"
        if (initial.get("status") != "pending_independent_review"
                or sha(first / initial_events) != initial.get("events_sha256")
                or sha(first / "response.json") != initial.get("response_sha256")
                or not initial.get("tool_events") or not initial.get("materials")
                or initial.get("run_id") != manifest["run_id"]
                or initial.get("conversion_sha256") != digest(packet)
                or framework["core_question"] != packet["core_question"]):
            raise ValueError("Framework collection requires an actual preliminary search for the same question")
    area.mkdir(exist_ok=True)
    budget = manifest["workload"]["11"]
    authorization = args.dev_run / "preliminary_budget_authorization.json"
    with job_lock(area):
        batch_cap = budget["max_batches"]
        if not framework and authorization.is_file():
            grant = load(authorization)
            extra = grant.get("additional_batches")
            if (grant.get("run_id") != manifest["run_id"]
                    or grant.get("manifest_sha256") != sha(args.dev_run / "run_manifest.json")
                    or grant.get("scope") != "preliminary"
                    or grant.get("base_batches") != batch_cap
                    or type(extra) is not int or extra < 1
                    or not isinstance(grant.get("authorization"), str) or not grant["authorization"].strip()):
                raise ValueError("Invalid preliminary material budget authorization")
            batch_cap += extra
            write(folder.parent / "preliminary_budget_receipt.json", {
                "base_batches": budget["max_batches"], "maximum_batches": batch_cap,
                "authorization_sha256": sha(authorization),
            })
        # An interrupted login before any CLI search does not consume a real search batch.
        used = sum(not (existing / "login_status.json").is_file()
                   or load(existing / "login_status.json").get("chatgpt") is not False
                   or (existing / "events.jsonl").exists()
                   for existing in area.glob("attempt_[0-9][0-9][0-9]") if existing.is_dir())
        if used >= batch_cap:
            raise ValueError("Qualitative search batch budget exhausted")
        folder.mkdir(exist_ok=False)
    write(folder / "conversion.json", packet)
    if framework:
        write(folder / "framework.json", framework)
        if args.theory_review:
            from shutil import copytree
            copytree(args.theory_review, folder / "theory_review")
    write(folder / "response.schema.json", schema(firsthand=firsthand))
    prompt = (
        "只使用原生实时网页搜索和打开，不用命令、文件、账户登录或爬虫。"
        f"核心问题：{packet['core_question']}。定性问题：{packet['new_question']}。"
        f"场域：{packet['context']}。最多 {budget['native_search_actions']} 次工具动作。"
        "优先查行动过程并找反例，记录访问边界。报道中的行动者陈述、记者转述、规则和实际行为分开。"
        "仅概述公开内容，不提供个人姓名、账号或可识别未成年人的信息；不抄写原文。"
        "不把规则或研究者推测当行为。说明不符合预期、来源差异和缺失。"
        "输出最多八条材料，区分可公开阅览和研究用途许可尚待核实。记录两路径的搜索词、"
        "核过的来源及失败，不将网页阅读称作民族志。"
    )
    if firsthand:
        prompt += (
            EVERYDAY_ACCOUNTS
            + "先检索公开平台的当事人原帖与互动，再查补充来源。"
            "亲历材料填写 context、action、result。辅助材料按原页面如实填写，未涉及的行动或结果留空。"
            "保留能修正已有框架的材料，无需当事人使用研究术语。"
            "保留与问题相关的行动过程、差异和反例，区分原帖自述与新闻中的引语。"
            "仅原始公开网络自述标为 online_qualitative / actor_statement。"
            "在 search_notes 逐条记录先查过的亲历来源、查询词及访问结果。无可用自述时在 gaps 说明缺口。"
        )
    else:
        prompt += "分别检索公开深度报道与二手访谈、公开网络互动及可核验的制度和事件资料。"
        prompt += PUBLIC_EVENT_SOURCES
    if framework:
        needs = [f"{item['name']}：{item['needed_material']}" for item in framework["dimensions"]]
        prompt += (f"本轮是框架形成后的定向材料收集。核心概念：{framework['core_concept']}。"
                   f"各维度所需材料：{'；'.join(needs)}。优先找反例与竞争机制，不限于初查材料。")
    if args.event_focus:
        prompt += "本轮集中追查亲历事件的互动、决策、理由与结果，缺失写明。"
    try:
        if args.external_materials:
            source = args.external_materials.resolve()
            shutil.copyfile(source, folder / "external_materials.json")
            data, _ = external_materials_batch(source, folder)
            write(folder / "response.json", {k: data[k] for k in ("materials", "search_notes", "gaps")})
            result = read_materials(folder, budget["native_search_actions"])
        else:
            code = invoke(cli_executable(), folder, prompt, folder / "response.schema.json",
                          timeout=budget["timeout_seconds"])
            if code:
                raise RuntimeError(f"Codex CLI returned {code}")
            result = read_materials(folder, budget["native_search_actions"])
        if firsthand:
            primary = [row["material_id"] for row in result["materials"]
                       if row["path"] == "online_qualitative" and row["kind"] == "actor_statement"
                       and all(isinstance(row.get(key), str) and row[key].strip()
                               for key in ("action", "result"))]
            if not any(isinstance(note, str) and note.strip() for note in result["notes"]):
                raise ValueError("Record the firsthand search and its access outcomes")
            if not primary and not any(isinstance(gap, str) and gap.strip() for gap in result["gaps"]):
                raise ValueError("Explain why no traceable firsthand accounts were retained")
            result["firsthand_search"] = {"material_ids": primary,
                                          "phase": "framework_collection" if framework else "preliminary"}
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        write(folder / "material_receipt.json", {"status": "search_incomplete", "reason": str(exc)})
        raise
    result.update(run_id=manifest["run_id"], conversion_sha256=digest(packet),
                  formal_eligible=False, material_kind="qualitative_empirical")
    if args.theory_review and framework:
        result["theory_review_sha256"] = sha(folder / "theory_review/provider_receipt.json")
    if framework:
        result.update(phase="framework_collection", framework_sha256=digest(framework),
                      preliminary_sha256=digest(initial))
    result.update(revision_link)
    write(folder / "material_receipt.json", result)
    print(len(result["materials"]))


if __name__ == "__main__":
    main()
