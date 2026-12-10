"""Build a method-aware writing plan from reviewed tasks and traceable sources."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "00_项目控制/v007_第7版/tools"))
from run_mode import digest, load, research_run, write, writing_policy
sys.path.insert(0, str(ROOT / "00_项目控制/v009_第9版/tools"))
from question_binding import binding, evidence_digest
sys.path.append(str(ROOT / "07_三稿独立写作/v014_第14版/tools"))
from length07 import qualitative_length

QUALITATIVE = {"secondary_interviews", "online_qualitative"}
QUALITATIVE_FIXED = {
    "problem": "问题的提出",
    "framework": "文献综述与分析框架",
    "case": "案例介绍",
    "conclusion": "结论与讨论",
}
FRAMEWORK_FIELDS = {
    "prior_explanation": "已有文献及解释",
    "gap": "已有解释的不足",
    "theory_choice": "适用理论及选择理由",
    "deduction": "结合问题的理论推演",
    "increment": "相对已有解释的增量",
    "integration": "维度如何合答问题并与理论对话",
}
CASE_FIELDS = {"background": "案例背景", "selection": "案例选择",
               "materials": "资料来源", "method": "研究方法"}
SUBSTANTIVE_REVIEW_QUESTIONS = [
    "1. 全文是否围绕同一个核心问题推进？",
    "2. 各章节之间是否具有真实的逻辑承接？",
    "3. 前一视角的未解问题是否引出后一视角，全部讨论后的统一评述是否支撑框架推导？",
    "4. 理论是否推导出有增量的分析维度，各维度与相应经验依据、反例及边界是否对应？",
    "5. 定性案例是否同时具有叙事完整性和分析价值？",
    "6. 段落是否存在重复论证、机械衔接或防御性表达？",
    "7. 摘要和结论是否准确回应研究发现？",
    "8. 如果调换两个章节的顺序，先后依赖会受何影响？并列章是否共用比较尺度？",
]

REVIEW_CRITERIA = [
    "各章和各节承担可执行的论证任务，材料定位可回查，且严格区分章节功能（不提前越位）。",
    "证据范围与计划提出的主张相符，跨章节及段落内部形成真实递进承接（检验有先后依赖的章节顺序及并列章节的共同尺度）。",
    "文献综述按解释路径层层递进、每篇文献承担明确论证功能并原则上置于最关键位置只出现一次。",
    "定性维度由理论推演并交代相对已有解释的增量，按经验比较结果组织章节，完整交代相关事件后展开解释，结论凝练为总起段加若干简短结论及解释段。",
    "标题和段落任务直接指明研究对象、行动和关系。清除作者自行添加的比喻与拟人，保留确需引用的原话与有明确定义的术语。",
    "定量方案遵循本项目的正式设计及结果口径，写作方案的结构检查不构成正式稿件验收。",
]


def prose(value, subject):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing writing task detail: {subject}")
    return value.strip()


def qualitative_order(packet):
    framework = packet["framework"]
    for key in FRAMEWORK_FIELDS:
        prose(framework.get(key), key)
    for key in CASE_FIELDS:
        prose(packet.get("case", {}).get(key), key)
    dimensions = framework["dimensions"]
    if not isinstance(dimensions, list) or not dimensions:
        raise ValueError("The theoretical framework requires analysis dimensions")
    titles = dict(QUALITATIVE_FIXED)
    for dimension in dimensions:
        key = prose(dimension.get("id"), "dimension ID")
        title = prose(dimension.get("title"), "dimension title")
        prose(dimension.get("deduction"), "dimension deduction")
        if key in titles or title in {*titles.values(), "经验分析", "理论讨论"}:
            raise ValueError("Each dimension needs its own distinct analytic chapter")
        titles[key] = title
    order = ["problem", "framework", "case", *(row["id"] for row in dimensions), "conclusion"]
    return order, titles


READING_FIELDS = ("question", "explanation", "finding", "conditions", "boundary",
                  "theoretical_relationship", "use")
TASK_FIELDS = {"question": "研究问题", "prior_understanding": "前置认识", "argument": "论证",
               "evidence_use": "经验依据及用途", "bridge": "下节承接"}


def progressive_review(packet, sources):
    readings = packet["core_readings"]
    if (not readings or not {key for key, row in sources.items() if row["kind"] == "literature"} <= set(readings)
            or any(sources.get(key, {}).get("kind") not in {"literature", "theory"} for key in readings)):
        raise ValueError("Supply a reading note for each core literature source")
    for key, note in readings.items():
        for field in READING_FIELDS:
            prose(note.get(field), f"{key}: {field}")
    paths = packet["review_paths"]
    if not paths:
        raise ValueError("Supply the literature explanation path")
    covered = set()
    for index, path in enumerate(paths):
        for field in ("question", "explanation", "open_question"):
            prose(path.get(field), field)
        if index:
            prose(path.get("transition"), "how this perspective addresses the previous gap")
        if packet.get("plan_contract") == "progressive_v2":
            units = path["argument_units"]
            if not units:
                raise ValueError("Supply argument units within each explanation")
            unit_sources = set()
            for unit in units:
                for field in ("claim", "relation", "new_understanding", "role"):
                    prose(unit.get(field), field)
                cited = set(unit["source_ids"])
                if not cited or not cited <= set(path["source_ids"]):
                    raise ValueError("An argument unit must use the path's source IDs")
                unit_sources.update(cited)
            if unit_sources != set(path["source_ids"]):
                raise ValueError("Each cited source needs a role in the argument")
        ids = path["source_ids"]
        if not ids or not set(ids) <= readings.keys():
            raise ValueError("Explanation paths must cite the core readings")
        covered.update(ids)
    if covered != readings.keys():
        raise ValueError("Each core reading must contribute to an explanation path")
    return prose(packet.get("review_synthesis"), "review synthesis after all paths")


def render(packet):
    method = packet["method"]
    if method not in {*QUALITATIVE, "quantitative"}:
        raise ValueError("Unknown research path")
    core = prose(packet.get("core_question"), "core question")
    synthesis = prose(packet.get("answer_strategy"), "how the paper answers the question")
    sources = packet["sources"]
    for identifier, source in sources.items():
        prose(identifier, "source identifier")
        prose(source.get("label"), "source label")
        prose(source.get("locator"), "source locator")
        if source.get("kind") not in {"theory", "literature", "empirical"}:
            raise ValueError("Specify theory, literature or empirical for each source")
    chapters = packet["chapters"]
    order = [chapter["id"] for chapter in chapters]
    if not chapters or len(order) != len(set(order)):
        raise ValueError("A complete plan needs distinct chapters")
    lines = ["# 论文写作方案", "", f"**核心问题** {core}", f"**回答路径** {synthesis}", ""]
    progressive = packet.get("plan_contract") in {"progressive", "progressive_v2"}
    if packet.get("plan_contract") == "progressive_v2":
        functions = {function for chapter in chapters for function in chapter["functions"]}
        if functions != {"problem", "literature", "framework", "method", "analysis", "conclusion"}:
            raise ValueError("Cover all six academic functions")
        for chapter in chapters:
            prose(chapter.get("contribution"), "chapter contribution to the paper")
    if progressive:
        if order[-1] != "conclusion":
            raise ValueError("Identify the closing argument as conclusion")
        synthesis = progressive_review(packet, sources)
        lines.extend(["## 文献解释路径", ""])
        for path in packet["review_paths"]:
            lines += [f"- {path['question']}。{path['explanation']}（{'、'.join(path['source_ids'])}）",
                      f"  待回答问题：{path['open_question']}"]
        lines += ["", f"**统一评述** {synthesis}", ""]
    titles = {}
    analytic = set()
    if method in QUALITATIVE:
        required, titles = qualitative_order(packet)
        if not progressive and order != required:
            raise ValueError("Qualitative chapters must match the framework dimensions in order")
        framework = packet["framework"]
        analytic = {row["id"] for row in framework["dimensions"]}
        if progressive:
            analytic = set()
            dimensions = {row["id"] for row in framework["dimensions"]}
            covered = set()
            for chapter in chapters:
                assigned = chapter.get("dimension_ids", [])
                if not set(assigned) <= dimensions:
                    raise ValueError("Chapters must reference analyzed dimensions")
                if assigned:
                    analytic.add(chapter["id"])
                    covered.update(assigned)
            if covered != dimensions:
                raise ValueError("The plan must account for each analyzed dimension")
        lines.extend(["## 分析框架的形成", ""])
        lines.extend(f"- **{label}** {framework[key]}" for key, label in FRAMEWORK_FIELDS.items())
        lines.extend(f"- **{row['title']}** {row['deduction']}" for row in framework["dimensions"])
        lines.extend(["", "## 案例与材料设计", ""])
        lines.extend(f"- **{label}** {packet['case'][key]}" for key, label in CASE_FIELDS.items())
        lines.append("")
    lines.extend(["## 正文章节及分节任务", ""])
    for chapter in chapters:
        key = chapter["id"]
        title = titles[key] if key in titles and not progressive else prose(chapter.get("title"), "chapter title")
        lines.extend([f"### {title}", "", f"**章节任务** {prose(chapter.get('task'), title)}",
                      f"**章节衔接** {prose(chapter.get('bridge'), title)}", ""])
        if progressive:
            lines.extend(f"**{label}** {prose(chapter.get(field), title)}"
                         for field, label in TASK_FIELDS.items() if field != "bridge")
            lines.append("")
        sections = chapter["sections"]
        if not isinstance(sections, list) or not sections:
            raise ValueError(f"{title} requires section-level tasks")
        used_kinds = set()
        for section in sections:
            section_title = prose(section.get("title"), "section title")
            refs = section.get("source_ids")
            if not isinstance(refs, list) or not refs or any(ref not in sources for ref in refs):
                raise ValueError(f"Missing or unknown materials for {section_title}")
            used_kinds.update(sources[ref]["kind"] for ref in refs)
            lines.extend([f"#### {section_title}", "",
                          f"- **任务** {prose(section.get('task'), section_title)}",
                          f"- **拟论证** {prose(section.get('argument'), section_title)}",
                          f"- **材料与用途** {prose(section.get('evidence_use'), section_title)}"
                          f"（{ '、'.join(refs) }）", ""])
            if progressive:
                lines.extend(f"- **{TASK_FIELDS[field]}** {prose(section.get(field), section_title)}"
                             for field in ("question", "prior_understanding", "bridge"))
                lines.append("")
            if "paragraphs" in section:
                paragraphs = section["paragraphs"]
                if not isinstance(paragraphs, list) or not paragraphs:
                    raise ValueError("Supply paragraph-level writing tasks")
                for number, paragraph in enumerate(paragraphs, 1):
                    lines.append(f"- 第 {number} 段 {prose(paragraph, section_title)}")
                lines.append("")
        if key in analytic and not {"empirical", "theory"} <= used_kinds:
            raise ValueError(f"{title} must integrate a theory source and empirical material")
    lines.extend(["## 材料索引", ""])
    lines.extend(f"- **{identifier}** {source['label']}，{source['locator']}"
                 for identifier, source in sources.items())
    return "\n".join(lines) + "\n"


def produce(work, packet, manifest, *, output=None):
    frozen_path = work / "s08_topic.json"
    question_binding = packet.get("question_binding")
    if frozen_path.is_file():
        frozen = load(frozen_path)
        method = frozen.get("research_method") or {}
        contract = frozen.get("question_contract")
        planned_question = packet["core_question"] if contract or not question_binding else packet.get("specific_question")
        if ((method and method.get("path") != packet["method"])
                or frozen["question"] != planned_question
                or contract and (planned_question != contract["core_question"]
                                 or packet.get("specific_question") != contract["empirical_question"])):
            raise ValueError("Writing plan must match the frozen method and question")
    matrix_path = None
    matrix_reference = packet.get("analysis_matrix")
    if matrix_reference:
        matrix_path = (work / matrix_reference).resolve()
        if not matrix_path.is_relative_to((work / "qualitative_framework").resolve()):
            raise ValueError("Use this run's framework analysis matrix")
        matrix = load(matrix_path)
        if question_binding and question_binding != binding(work, matrix_path.parent):
            raise ValueError("Research question binding changed")
        if question_binding and (packet["core_question"] != question_binding["core_question"]
                                 or matrix.get("question_binding") != question_binding
                                 or matrix.get("collection_sha256") != hashlib.sha256(
                                     json.dumps(load(matrix_path.parent / "material_receipt.json"),
                                                sort_keys=True, ensure_ascii=False,
                                                separators=(",", ":")).encode()).hexdigest()):
            raise ValueError("Matrix is not bound to this question and receipt")
        analytical = packet["framework"]["dimensions"]
        if [row["dimension_id"] for row in matrix["rows"]] != [row["id"] for row in analytical]:
            raise ValueError("Writing plan must preserve the matrix dimensions")
        framework_name = ("framework.json" if question_binding else
                          matrix_path.name.replace("analysis_matrix", "framework", 1))
        frozen_framework = load(matrix_path.with_name(framework_name))
        framework_bytes = json.dumps(frozen_framework, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()
        if (matrix["framework_sha256"] != hashlib.sha256(framework_bytes).hexdigest()
                or frozen_framework["core_question"] != packet["core_question"]
                or frozen_framework["core_concept"] != packet["framework"].get("core_concept")):
            raise ValueError("Analysis matrix and writing framework differ")
    if packet.get("plan_contract") in {"progressive", "progressive_v2"} and packet["method"] in QUALITATIVE:
        if not matrix_path or not question_binding:
            raise ValueError("Progressive qualitative planning requires the bound analysis matrix")
        by_dimension = {row["dimension_id"]: {ref["material_id"] for ref in row["evidence"]
                                             if ref["relation"] != "context"}
                        for row in matrix["rows"]}
        for chapter in packet["chapters"]:
            citations = {ref for section in chapter["sections"] for ref in section["source_ids"]}
            for dimension in chapter.get("dimension_ids", []):
                evidence = by_dimension.get(dimension, set())
                if evidence and not citations & evidence:
                    raise ValueError("An analyzed dimension needs its own matrix evidence in the plan")
        known_materials = {row["material_id"] for row in load(
            matrix_path.parent / "material_receipt.json")["materials"]}
        if any(key not in known_materials for key, source in packet["sources"].items()
               if source["kind"] == "empirical"):
            raise ValueError("The plan references empirical sources outside the receipt")
        literature = {row["article_id"] for row in load(work / "merged_literature.json")["rows"]}
        if not set(packet["core_readings"]) <= literature:
            raise ValueError("Core reading notes must bind verified literature IDs")
        if packet["plan_contract"] == "progressive_v2":
            theories = load(work / "initial/theories.json")
            theory_ids = {row.get("theory_id") or row.get("id") or ("T_" + evidence_digest(row)[:20])
                          for row in theories}
            known = {"literature": literature, "theory": theory_ids | literature, "empirical": known_materials}
            if any(key not in known.get(source.get("kind"), set()) for key, source in packet["sources"].items()):
                raise ValueError("Every plan source must be present in the frozen literature, theory or material records")
            for chapter in packet["chapters"]:
                for section in chapter["sections"]:
                    paragraphs = section.get("paragraphs")
                    if (not isinstance(paragraphs, list) or not paragraphs
                            or any(not isinstance(item, str) or not item.strip() for item in paragraphs)
                            or len(set(paragraphs)) != len(paragraphs)):
                        raise ValueError("Every section requires distinct paragraph-level writing tasks")
    text = render(packet)
    mode = writing_policy(manifest)["deliverable"]
    output = output or work / "writing"
    output.mkdir(exist_ok=False)
    plan = output / "论文写作方案.md"
    plan.write_text(text, encoding="utf-8")
    length = {}
    if manifest.get("run_mode") == "formal" and packet.get("plan_contract") in {"progressive", "progressive_v2"}:
        explicit = packet.get("body_length_target")
        length["length_plan"] = dict(qualitative_length(packet, 14000 if explicit is None else explicit, formal=True),
                                     enforced=True, policy="formal_13000_15000")
    write(output / "writing_plan_review_request.json", {
        **length,
        "run_id": manifest["run_id"], "run_mode": manifest.get("run_mode", "dev"), "formal_eligible": False,
        "method": packet["method"], "requested_deliverable": mode, "status": "plan_prepared",
        "input_sha256": digest(packet), "plan_sha256": hashlib.sha256(plan.read_bytes()).hexdigest(),
        "topic_sha256": hashlib.sha256(frozen_path.read_bytes()).hexdigest() if frozen_path.is_file() else None,
        "analysis_matrix_sha256": hashlib.sha256(matrix_path.read_bytes()).hexdigest() if matrix_path else None,
        "review_criteria": REVIEW_CRITERIA,
        "delivery_expectations": {
            "word_template": "china_social_sciences",
            "front_matter": "准备中英文题名及关键词。摘要在300字内概括社会学问题、资料与方法、主要发现及理论意义。",
            "citations": "正文保留可追溯的引证标记，来源著录及页码按已核实信息登记，由V14程序渲染页下注。",
        },
        "substantive_review_questions": SUBSTANTIVE_REVIEW_QUESTIONS,
        "review_status": "pending",
        "question_binding": question_binding,
        "full_draft_entry": ("formal_candidate_with_upstream_gates"
                             if manifest.get("run_mode") == "formal"
                             else "existing_quantitative_with_upstream_gates"
                             if mode == "full" and packet["method"] == "quantitative"
                             else "planned" if mode == "full" else "not_requested"),
    })
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev-run", "--run", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--body-length-target", type=int)
    args = parser.parse_args()
    manifest = research_run(args.dev_run)
    packet = load(args.input)
    if args.body_length_target is not None:
        packet["body_length_target"] = args.body_length_target
    print(produce(args.dev_run, packet, manifest))


if __name__ == "__main__":
    main()
