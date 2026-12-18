"""社会学写作入口。离线准备证据包，沿既有定量流程接收和验收稿件。"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1]
ROOT = MODULE.parents[1]
CONTROL = ROOT / "00_项目控制/v004_第4版"

# 与04—06使用同一个项目运行目录和锁。
with (CONTROL / "module_registry.json").open(encoding="utf-8-sig") as stream:
    SHARED = next(row["path"] for row in json.load(stream)["modules"] if row["module_id"] == "04")
sys.path.insert(0, str(ROOT / SHARED / "tools"))
from runtime import csv_write, file_lock, inside, integrity, load, now, run_directory, sha, value_hash, verify_locks, write

from inputs07 import collect, locked_output, stage_input
from length07 import length_report, quantitative_length
from manuscript07 import audit, read_checklist, review
from language07 import style_findings
from exemplars07 import writing_examples
from paragraph07 import (
    PLAN_ID,
    SHARED_STYLE_PRINCIPLES,
    check_paragraphs,
    compile_plan,
    literature_material,
    research_catalog,
    style_resource,
)

VERSION = 14
CHECKLIST = MODULE / "templates/architecture_self_check.csv"


def plan(inputs, config=None):
    if inputs.get("s08_run"):
        from s08_inputs07 import frozen_source, qualitative
        source = frozen_source(inputs["s08_run"])
        if source[1]["research_method"]["path"] != "quantitative":
            if inputs.get("run_id"):
                raise ValueError("定性 S08 使用自己的运行目录")
            ready, _ = qualitative(source, inputs.get("analysis_attempt", "attempt_001"), inputs.get("writing_attempt"))
            return dict(ready, inputs=dict(inputs))
        if not inputs.get("run_id"):
            return {"run_id": source[0].name, "status": "needs_review", "method": "quantitative",
                    "errors": ["指定完成 G4–G6 校验并绑定本 S08 的 main 运行 --run-id"]}
    run = run_directory(inputs["run_id"])
    data = load(run / "run_manifest.json")
    errors, pack, _ = collect_for_plan(run, data, inputs)
    return {"run_id": run.name, "stage_id": "07", "status": "needs_review" if errors else "ready",
            "errors": errors, "pack_id": value_hash(pack) if pack else None, "inputs": dict(inputs),
            "writing_mode": data.get("writing_mode"), "draft_labels": data.get("draft_labels"),
            "submission_enabled": False}


def collect_for_plan(run, data, inputs):
    errors, pack, bundles = collect(run, data, MODULE, VERSION)
    if errors or not inputs.get("s08_run"):
        return errors, pack, bundles
    from s08_inputs07 import frozen_source
    source, freeze, _, _, _, locks = frozen_source(inputs["s08_run"])
    manifest_path, manifest = stage_input(run, next(row for row in data["stages"] if row["stage_id"] == "05"), "05")
    design = load(locked_output(manifest_path.parent, manifest, "analysis_design.json"))
    frozen_sha = next(row["sha256"] for row in locks if row["path"] == str(source / "s08_topic.json"))
    if (freeze["research_method"]["path"] != "quantitative" or design.get("s08_sha256") != frozen_sha
            or design.get("question") != freeze["question"]):
        return ["G5 未绑定同一量化 S08 和研究问题"], None, {}
    pack["s08"] = {"sha256": frozen_sha, "scope": freeze["scope"], "formal_eligible": False,
                   "question": freeze["question"]}
    pack["input_files"].extend(locks)
    return errors, pack, bundles


@contextmanager
def research_lock(run):
    lock = run / ".research.lock"
    with lock.open("x", encoding="utf-8") as stream:
        json.dump({"pid": os.getpid(), "created_at": now()}, stream)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def freeze_json(path, data):
    if path.exists():
        if load(path) != data:
            raise ValueError(f"冻结文件内容发生变化: {path.name}")
    else:
        write(path, data)


def prepare(planned, paragraph_plan=None):
    if planned.get("method") in {"secondary_interviews", "online_qualitative"}:
        from s08_inputs07 import frozen_source, qualitative
        if paragraph_plan:
            raise ValueError("定性写作任务按经验矩阵组织")
        inputs = planned["inputs"]
        current, task = qualitative(frozen_source(inputs["s08_run"]), inputs.get("analysis_attempt", "attempt_001"), inputs.get("writing_attempt"))
        if not task or current["pack_id"] != planned["pack_id"]:
            raise ValueError("定性分析未就绪或已变化")
        work = inside(ROOT, Path("runs/v6-s08") / current["run_id"] / current["pack_id"])
        output = work / "writing_task.json"
        freeze_json(output, task)
        return dict(planned, writing_task=str(output))
    run = run_directory(planned["run_id"])
    with research_lock(run):
        return prepare_locked(planned, run, paragraph_plan)


def prepare_locked(planned, run, paragraph_plan):
    data = load(run / "run_manifest.json")
    errors, pack, bundles = collect_for_plan(run, data, planned["inputs"])
    if errors or value_hash(pack) != planned["pack_id"]:
        raise ValueError(f"上游未就绪或已变化: {errors}")
    pack_id = planned["pack_id"]
    work = inside(run, Path("frozen") / pack_id)
    manifest = work / "frozen_manifest.json"
    freeze_json(manifest, pack)
    requirements = pack["writing_requirements"]
    rule_file = inside(ROOT, requirements["path"])
    rule_bytes = rule_file.read_bytes()
    if sha256(rule_bytes).hexdigest() != requirements["sha256"]:
        raise ValueError("文字要求已变化，须重新准备写作任务")
    units, rules = style_resource(pack["paragraph_style"], pack["writing_architecture"], pack["style_ids"])
    catalog = research_catalog(bundles, pack["eligible_literature_ids"])
    task = {"pack_id": pack_id, "pack_manifest_sha256": sha(manifest),
            "labels": pack["draft_labels"], "writing_architecture": pack["writing_architecture"],
            "language_style": pack["language_style"], "style_materials": pack["style_materials"],
            "writing_exemplars": writing_examples(pack["writing_exemplars"], ROOT),
            "writing_requirements": dict(requirements, text=rule_bytes.decode("utf-8-sig")),
            "shared_style_principles": list(SHARED_STYLE_PRINCIPLES),
            "research_question": bundles["05"].get("analysis_design", {}).get("question"),
            "accepted_hypotheses": [
                {key: row[key] for key in ("hypothesis_id", "statement", "mechanism", "scope_limit") if row.get(key)}
                for row in bundles["05"].get("hypotheses", [])
                if row.get("review_status") == "accepted"
            ],
            "reader_questions": [row for row in read_checklist(CHECKLIST) if row["category"] == "读者问题"],
            "literature_outline": literature_material(bundles["04"], pack["eligible_literature_ids"]),
            "paragraph_outline": {
                "schema_version": 1,
                "instructions": "先读冻结材料，为本稿按真实论证安排段落。每段填标题、功能单元、承接内容、具体目的和相应证据编号。"
                                "将提纲交给 prepare --paragraph-plan，随后按产出的逐段任务起草。各功能单元允许合并或拆分。综述逐路径填写 literature_paths，相关段落以 sources.view_ids 绑定。",
                "units": units, "available_source_ids": {field: sorted(rows) for field, rows in catalog.items()},
            },
            "method_library_binding": pack["method_library_binding"], "upstream_manifests": pack["upstream_manifests"],
            "instruction": "以细纲和本章冻结材料为主推进正文，用冻结假设、原模型与结果说明各项比较怎样共同回答研究问题。"
                           "在材料支持范围内直接展开论证，必要限定放在影响判断的位置；用学术而自然的中文写作，普通文献以内容领句、出处随论述标注，经典理论对话可直接提作者。"
                           "内部编码、证据核验和审查台账按原接口留给后台处理。三稿模式分别在独立上下文写作，各稿只读同一冻结包。"}
    if "s08" in pack:
        task["s08"] = pack["s08"]
        task["research_question"] = pack["s08"]["question"]
    task_path = work / "writing_task.json"
    freeze_json(task_path, task)
    ready = dict(planned, frozen_manifest=str(manifest), writing_task=str(task_path),
                 paragraph_plan_status="outline_required")
    if paragraph_plan:
        outline = load(inside(ROOT, paragraph_plan))
        compiled = compile_plan(outline, pack_id, pack["draft_labels"], units, rules, catalog,
                                pack["writing_exemplars"])
        target = outline.get("body_length_target")
        profile = load(inside(ROOT, pack["writing_architecture"]["profile_path"]))
        structure = [{"heading": f"{number}、{item['title']}", "functions": [item["id"]]}
                     for number, item in zip("一二三四五六", profile["sections"])]
        formal = data.get("run_mode") == "formal" or pack.get("s08", {}).get("scope") == "formal_candidate"
        compiled["length_plan"] = dict(
            quantitative_length(structure, 14000 if target is None else target, formal=formal),
            enforced=formal or target is not None,
        )
        compiled["research_question"] = task["research_question"]
        if task.get("accepted_hypotheses"):
            compiled["accepted_hypotheses"] = task["accepted_hypotheses"]
        chapter_lengths = {row["chapter"]: row for row in compiled["length_plan"].get("chapters", [])}
        for paragraph_task in compiled["paragraphs"]:
            if paragraph_task["heading"] in chapter_lengths:
                paragraph_task["section_length"] = chapter_lengths[paragraph_task["heading"]]
        compiled["writing_task_sha256"] = sha(task_path)
        compiled["outline_sha256"] = value_hash(outline)
        identity = value_hash(compiled)
        path = work / "paragraph_plans" / f"{identity}.json"
        freeze_json(path, compiled)
        ready.update(paragraph_plan_status="ready", paragraph_plan_id=identity, paragraph_task=str(path))
    return ready


def load_paragraph_plan(work, pack_id, label, identity, task_hash):
    if not isinstance(identity, str) or not PLAN_ID.fullmatch(identity):
        raise ValueError(f"{label} 须提交 prepare 生成的 paragraph_plan_id")
    path = inside(work, Path("paragraph_plans") / f"{identity}.json")
    seal = file_lock(path)
    compiled = load(path)
    if (value_hash(compiled) != identity or compiled["pack_id"] != pack_id or compiled["label"] != label
            or compiled["writing_task_sha256"] != task_hash or sha(path) != seal["sha256"]):
        raise ValueError(f"{label} 段落任务的内容、证据包或草稿标签不匹配")
    return compiled, seal


def output_draft(draft, work, source_dir, label, pack, pack_id, pack_digest, bundles, profile, compiled):
    path = inside(ROOT, source_dir / draft["manuscript"])
    manuscript = path.read_bytes()
    metadata = {k: v for k, v in draft.items() if k not in ("review", "manuscript")}
    subject = {"pack_id": pack_id, "label": label, "manuscript_sha256": sha(path), "draft": metadata}
    errors = []
    if draft.get("pack_id") != pack_id or not draft.get("authorship"):
        errors.append("稿件须标明作者工具或人工起草信息，并锁定同一证据包")
    if pack["writing_mode"] == "three_plus_review" and (
            not draft.get("context_id") or draft.get("other_drafts_accessed") is not False):
        errors.append("三稿需提供各自独立上下文与未读取他稿的声明")
    text = manuscript.decode("utf-8-sig").replace("\r\n", "\n")
    counts, claims = audit(draft, text, profile, bundles, read_checklist(CHECKLIST), errors,
                           eligible_literature=pack["eligible_literature_ids"])
    if "length_plan" in compiled:
        configured = compiled["length_plan"]
        actual = quantitative_length(
            counts["structure"], configured["target"], formal=configured["minimum"] == 13000,
        )
        counts["length_report"] = length_report(counts["section_characters"], actual)
        if configured["enforced"] and not counts["length_report"]["within_range"]:
            errors.append("有效正文总量偏离已确认范围，须结合缺失论证定位返修")
    notes = draft.get("paragraph_review", {})
    check_paragraphs(compiled, notes, text, counts["structure"], claims, errors)
    findings = style_findings(text)
    signoff = load(inside(ROOT, source_dir / draft["review"])) if draft.get("review") else {}
    digest = review(subject, signoff, errors)
    output = work / "drafts" / label
    output.mkdir(parents=True)
    (output / "manuscript.md").write_bytes(manuscript)
    write(output / "writing_plan.json", counts)
    write(output / "draft_input.json", metadata)
    write(output / "language_review.json", {"paragraph_plan_id": draft["paragraph_plan_id"],
                                              "paragraphs": notes, "findings": findings})
    write(output / "quality_review_request.json", {
        "content_sha256": digest, "decision": "pending", "reviewer": None, "reviewed_at": None,
        **({"length_report": counts["length_report"]} if "length_report" in counts else {}),
        "language_observations": findings,
        "assessment": None, "technical_errors": [e for e in errors if not e.startswith("需要研究复核")],
        "instruction": "逐段核对论证推进、句式和措辞是否完成计划，再核实事实、数字、样本、引用和因果措辞。结合学术表达正反例判断术语、主体、句子层次和承接。定位原句，解释阅读障碍，保持证据与判断的对应。核对不同模型怎样共同回答问题，指出具体缺失的推理及可用于修正的原结果。按共享文字要求核对引文领句和摘要概括。检查重复防御并保留必要限定。给出可局部执行的评语。逐项核实读者能找到问题、意义、证据、答案及来源，对照引言、摘要与讨论的对象、比较和结论强度，并核实综述逐路径的判断。"
    })
    if signoff:
        write(output / "quality_review.json", signoff)
    checks = [dict(row, **{k: draft.get("checks", {}).get(row["check_id"], {}).get(k, row[k])
                           for k in ("status", "evidence_or_note")}) for row in read_checklist(CHECKLIST)]
    csv_write(output / "architecture_self_check.csv", checks, list(checks[0]))
    csv_write(output / "self_check.csv", [
        {"draft_id": label, "check_id": f"G7-{i:02d}", "category": "写作验收", "finding": e, "status": "needs_review"}
        for i, e in enumerate(errors, 1)
    ] or [{"draft_id": label, "check_id": "G7", "category": "写作验收", "finding": "技术检查及绑定的实质复核通过", "status": "passed"}],
        ("draft_id", "check_id", "category", "location", "evidence_id", "result_id", "finding", "status"))
    csv_write(output / "claims.csv", [dict(row, draft_id=label, verification_status="accepted" if not errors else "pending_review")
                                     for row in claims],
        ("claim_id", "draft_id", "sentence_id", "claim_text", "claim_type", "paper_ids", "evidence_ids",
         "result_ids", "scope_limit", "verification_status", "paragraph_id"))
    write(output / "draft_manifest.json", {
        "schema_version": 1, "run_id": pack["run_id"], "draft_id": label, "writing_mode": pack["writing_mode"],
        "pack_id": pack_id, "pack_manifest_sha256": pack_digest, "writing_architecture": pack["writing_architecture"],
        "paragraph_plan_id": draft["paragraph_plan_id"],
        "context_id": draft.get("context_id"), "other_drafts_accessed": draft.get("other_drafts_accessed"),
        "authorship": draft.get("authorship"), "model": draft.get("model"), "prompt_version": draft.get("prompt_version"),
        "output_files": [file_lock(p) for p in sorted(output.iterdir())],
        "status": "needs_review" if errors else "passed",
    })
    return {"draft_id": label, "errors": errors, "body_characters": counts["body_characters"]}


def record(run, data, work, manifest):
    manifest["finished_at"] = now()
    manifest["output_files"] = [file_lock(path) for path in sorted(work.rglob("*"))
                                if path.is_file() and path != work / "stage_manifest.json"]
    path = work / "stage_manifest.json"
    write(path, manifest)
    stage = next(row for row in data["stages"] if row["stage_id"] == "07")
    stage.update(status=manifest["status"], attempt=manifest["attempt"], manifest_path=str(path),
                 manifest_sha256=sha(path), gate_report=str(work / "gate_report.json"))
    stage.pop("stale_reason", None)
    for row in data["stages"]:
        if row["stage_id"] in ("08", "09") and row["status"] not in ("planned", "skipped", "stale"):
            row.update(status="stale", stale_reason="stage_07 attempt changed")
    data["updated_at"] = now()
    data["implemented_stage_executors"] = sorted(set(data.get("implemented_stage_executors", [])) | {"07"})
    write(run / "run_manifest.json", data)
    with (run / "events.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"at": now(), "stage": "07", "attempt": manifest["attempt"],
                                 "status": manifest["status"]}, ensure_ascii=False) + "\n")


def execute(planned, context=None):
    if planned.get("method") in {"secondary_interviews", "online_qualitative"}:
        from qualitative07 import run_loop, publish_current
        if planned.get("status") != "ready":
            raise ValueError("定性写作计划尚未就绪")
        run = inside(ROOT, planned["inputs"]["s08_run"])
        with research_lock(run):
            prepared = prepare(planned)
            task_path = Path(prepared["writing_task"])
            root = task_path.parent / "stage_07"
            root.mkdir(exist_ok=True)
            numbers = [int(p.name[8:]) for p in root.glob("attempt_*") if re.fullmatch(r"attempt_\d+", p.name)]
            work = root / f"attempt_{max(numbers, default=0) + 1:03d}"
            provider = (context or {}).get("provider")
            task = load(task_path)
            if numbers and task.get("reviewed_writing_plan", {}).get("plan_contract") == "progressive_v2":
                latest = root / f"attempt_{max(numbers):03d}"
                gate = latest / "qualitative_gate.json"
                if gate.is_file():
                    prior = load(gate)
                    awaiting = str((prior.get("feedback") or {}).get("error", "")).startswith("awaiting_external_agent:")
                    if prior["status"] == "blocked" and (not prior["history"] or awaiting) and load(latest / "writing_task.json") == task:
                        work = latest
            result = run_loop(task, work, provider=provider) if provider else run_loop(task, work)
            publish_current(work)
            return result
    if planned.get("stage_id") != "07" or planned.get("status") != "ready":
        raise ValueError("第7步计划尚未就绪")
    run = run_directory(planned["run_id"])
    with research_lock(run):
        return execute_locked(planned, run)


def execute_locked(planned, run):
    data = load(run / "run_manifest.json")
    errors, pack, bundles = collect_for_plan(run, data, planned["inputs"])
    pack_id = planned["pack_id"]
    if errors or value_hash(pack) != pack_id:
        raise ValueError(f"上游未就绪或已变化: {errors}")
    if "s08" in pack:
        raise ValueError("候选 S08 写作任务保留原资格，不能登记为 main 正式稿件")
    frozen = run / "frozen" / pack_id / "frozen_manifest.json"
    if load(frozen) != pack:
        raise ValueError("冻结包不匹配，先运行 prepare")
    input_path = inside(ROOT, planned["inputs"]["input"])
    input_lock = file_lock(input_path)
    request = load(input_path)
    drafts = request["drafts"]
    if set(drafts) != set(pack["draft_labels"]):
        raise ValueError(f"本次运行只接受指定稿件标签: {pack['draft_labels']}")
    if pack["writing_mode"] == "three_plus_review":
        contexts = {d.get("context_id") for d in drafts.values()}
        paths = {inside(ROOT, input_path.parent / d["manuscript"]) for d in drafts.values()}
        if len(contexts) != 3 or None in contexts or len(paths) != 3 or len({sha(p) for p in paths}) != 3:
            raise ValueError("三稿须分别提供独立上下文标识与独立稿件")
    task_lock = file_lock(frozen.parent / "writing_task.json")
    prepared = {}
    paragraph_locks = []
    for label in pack["draft_labels"]:
        compiled, seal = load_paragraph_plan(frozen.parent, pack_id, label,
                                             drafts[label].get("paragraph_plan_id"), task_lock["sha256"])
        prepared[label] = compiled
        paragraph_locks.append(seal)
    locks = [input_lock, file_lock(frozen), task_lock, *paragraph_locks] + pack["input_files"] + [
        file_lock(inside(ROOT, input_path.parent / draft[key]))
        for draft in drafts.values() for key in ("manuscript", "review") if draft.get(key)
    ]
    stage = run / "stage_07"
    numbers = [int(p.name[8:]) for p in stage.glob("attempt_*") if re.fullmatch(r"attempt_\d+", p.name)]
    number = max(numbers, default=0) + 1
    work = stage / f"attempt_{number:03d}"
    work.mkdir(parents=True)
    manifest = {"schema_version": 1, "stage_id": "07", "run_id": run.name, "module_version": VERSION,
                "attempt": number, "started_at": now(), "status": "running", "gate_report": "gate_report.json",
                "input_files": locks, "config_sha256": value_hash(data["config_snapshot"]),
                "root_requirements_sha256": sha(ROOT / "基础要求.md"),
                "upstream_manifests": list(pack["upstream_manifests"].values()), "pack_id": pack_id,
                "writing_mode": pack["writing_mode"], "seed": pack["seed"], "environment": {"python": sys.version},
                "submission_enabled": False}
    report = {"gate": "G7", "run_id": run.name, "status": "running", "drafts": [], "errors": [],
              "writing_mode": pack["writing_mode"], "business_quality_automatic": False}
    write(work / "stage_manifest.json", manifest)
    try:
        profile = load(inside(ROOT, pack["writing_architecture"]["profile_path"]))
        report["drafts"] = [output_draft(drafts[label], work, input_path.parent, label, pack, pack_id,
                                         sha(frozen), bundles, profile, prepared[label])
                            for label in pack["draft_labels"]]
        changed = verify_locks(locks)
        report["errors"] = [e for row in report["drafts"] for e in row["errors"]]
        if changed:
            report["errors"].append(f"运行时输入变动: {changed}")
        report["status"] = "stale" if changed else "needs_review" if report["errors"] else "passed"
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        report.update(status="failed", errors=[f"{type(exc).__name__}: {exc}"])
    finally:
        if report["status"] == "running":
            report.update(status="failed", errors=["第7步中断"])
        manifest["status"] = report["status"]
        write(work / "gate_report.json", report)
        record(run, data, work, manifest)
    return dict(report, attempt_path=str(work))


def validate(artifacts, evidence=None):
    work = inside(ROOT, artifacts)
    if (work / "qualitative_gate.json").is_file():
        from qualitative07 import validate_delivery
        return validate_delivery(work)
    manifest = load(work / "stage_manifest.json")
    run = run_directory(manifest["run_id"])
    data = load(run / "run_manifest.json")
    current = next(row for row in data["stages"] if row["stage_id"] == "07")
    path, mf = stage_input(run, current, "07")
    if work != path.parent:
        raise ValueError("只允许交付当前有效的第7步稿件")
    return load(locked_output(work, mf, "gate_report.json"))


def export(artifacts, target_profile="china_social_sciences"):
    if (inside(ROOT, artifacts) / "qualitative_gate.json").is_file():
        from qualitative07 import export_delivery
        result = export_delivery(inside(ROOT, artifacts))
        if target_profile:
            from word07 import export_word

            manuscript = Path(result["files"]["manuscript.md"])
            draft = load(manuscript.parent / "intake.json")["subject"]["draft"]
            destination = manuscript.with_name(f"manuscript-{target_profile}.docx")
            result["files"]["manuscript.docx"] = str(export_word(
                manuscript, destination, target_profile, draft["references"]))
        return result
    report = validate(artifacts)
    work = inside(ROOT, artifacts)
    mode = report["writing_mode"]
    manifest = load(work / "stage_manifest.json")
    outputs = manifest["output_files"]
    if target_profile:
        from word07 import export_word

        outputs = list(outputs)
        for manuscript in sorted((work / "drafts").glob("*/manuscript.md")):
            draft = load(manuscript.with_name("draft_input.json"))
            destination = work.parent / f"{work.name}-{manuscript.parent.name}-{target_profile}.docx"
            outputs.append(file_lock(export_word(
                manuscript, destination, target_profile, draft["references"])))
    run = run_directory(manifest["run_id"])
    frozen = run / "frozen" / manifest["pack_id"] / "frozen_manifest.json"
    return {"status": "passed", "destination": "single_delivery" if mode == "single" else "stage_08_review",
            "submission_enabled": False, "frozen_manifest": str(frozen),
            "analysis_manifest": load(frozen)["upstream_manifests"]["06"], "files": outputs}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for command in ("status", "prepare", "run"):
        sub = commands.add_parser(command)
        sub.add_argument("--run-id")
        sub.add_argument("--s08-run")
        sub.add_argument("--analysis-attempt", default="attempt_001")
        sub.add_argument("--writing-attempt")
        if command == "run":
            sub.add_argument("--input")
            sub.add_argument("--external-agent", action="store_true")
        elif command == "prepare":
            sub.add_argument("--paragraph-plan")
    commands.add_parser("validate").add_argument("--attempt", required=True)
    delivery = commands.add_parser("export")
    delivery.add_argument("--attempt", required=True)
    delivery.add_argument("--word", nargs="?", const="china_social_sciences",
                          choices=("china_social_sciences", "author_date"), default="china_social_sciences")
    args = cli.parse_args(argv)
    try:
        if args.command == "validate":
            result = validate(args.attempt)
        elif args.command == "export":
            result = export(args.attempt, args.word)
        else:
            if args.run_id is None and args.s08_run is None:
                raise ValueError("指定 --run-id 或 --s08-run")
            inputs = {"run_id": args.run_id, "input": getattr(args, "input", None)}
            if args.s08_run:
                inputs.update(s08_run=args.s08_run, analysis_attempt=args.analysis_attempt,
                              writing_attempt=args.writing_attempt)
            planned = plan(inputs)
            result = planned
            if planned["status"] == "ready":
                if args.command == "prepare":
                    result = prepare(planned, args.paragraph_plan)
                elif args.command == "run":
                    if planned.get("method") not in {"secondary_interviews", "online_qualitative"} and not args.input:
                        raise ValueError("定量写作须指定 --input")
                    if getattr(args, "external_agent", False):
                        from qualitative07 import external_file_provider
                        result = execute(planned, context={"provider": external_file_provider})
                    else:
                        result = execute(planned)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] in ("passed", "ready") else 3
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
