"""Stage 1 of writing_b: select concrete structure_library options and build outline."""
from __future__ import annotations

import re
from pathlib import Path

from ingest import STRUCTURE_LIB, load_json, sha256_file, write_json

FORBIDDEN_SECTION_PATTERNS = [
    re.compile(r"证据缺项|核验门槛|核查门槛|材料缺口|可证边界|未核实|仍未知"),
]


def load_structure_library() -> dict:
    return load_json(STRUCTURE_LIB)


def build_outline_request(work_dir: str | Path, *, target_words: int = 13000) -> dict:
    """Build a clean, concise outline generation request driven by structure_library."""
    work = Path(work_dir).resolve()
    brief = load_json(work / "clean_brief.json")
    lib = load_structure_library()
    route = brief["route"]

    # Trim raw texts to compact excerpts for outline stage while preserving full case context
    compact_brief = dict(brief)
    compact_brief["raw_case_texts"] = [
        {"file": row["file"], "chars": row["chars"], "excerpt": row["text"][:1500]}
        for row in brief.get("raw_case_texts", [])
    ]

    instruction = (
        "你是社会学论文写作者。请严格依据给定的 structure_library（结构库）和 clean_brief（已定研究问题、命题或假设、文献与经验材料），"
        "先为每个模块从结构库中选定最贴合本课题的具体选项，再输出完整、逻辑递进的论文细纲（JSON）。\n"
        "要求：\n"
        "1. 严格服从已定研究问题与命题/假设，不擅自改题。\n"
        "2. 细纲必须包含 selections（6个模块的结构库选项编号及简短选择理由）和 chapters（完整章节、小节、逐段论证任务、所选文献或案例及段间承接）。\n"
        "3. 禁止设置“证据缺项”“核验门槛”“材料缺口”等审计式章节或小节；不要使用比喻或拟人。\n"
        f"4. 目标全文字数约 {target_words} 字，合理分配各章篇幅。\n"
        "只输出一个合法 JSON 对象，包含 title, route, target_words, core_argument, selections, chapters。"
    )
    request = {
        "stage": "writing_b_outline",
        "route": route,
        "target_words": target_words,
        "instruction": instruction,
        "structure_library": lib,
        "clean_brief": compact_brief,
    }
    write_json(work / "outline_request.json", request)
    return request


def validate_outline(outline: dict, route: str | None = None) -> list[str]:
    """Deterministically validate structure_library selections and outline integrity."""
    errors: list[str] = []
    lib = load_structure_library()["modules"]
    actual_route = route or outline.get("route") or "qualitative"
    if actual_route not in {"qualitative", "quantitative"}:
        errors.append(f"不支持的研究路线: {actual_route}")

    if not str(outline.get("title", "")).strip():
        errors.append("缺少论文标题 title")
    if not str(outline.get("core_argument", "")).strip():
        errors.append("缺少全文核心判断 core_argument")

    sel = outline.get("selections")
    if not isinstance(sel, dict):
        errors.append("缺少结构库选项 selections")
        return errors

    # Module 1: problem
    prob = sel.get("problem", {})
    if prob.get("entry") not in lib["problem"]["entry_options"]:
        errors.append("问题提出未选定合法的切入方式（A/B/C/D）")
    if str(prob.get("question_type")) not in lib["problem"]["question_type_options"]:
        errors.append("问题提出未选定合法的发问类型（1/2/3）")
    if str(prob.get("significance")) not in lib["problem"]["significance_options"]:
        errors.append("问题提出未选定合法的理论意义定位（1/2/3/4）")

    # Module 2: literature
    lit = sel.get("literature", {})
    if lit.get("organization") not in lib["literature"]["organization_options"]:
        errors.append("文献综述未选定合法的组织结构（A/B/C/D）")
    if str(lit.get("contribution_position")) not in lib["literature"]["contribution_position_options"]:
        errors.append("文献综述未选定合法的贡献安放位置（1/2）")

    # Module 3: framework
    fw = sel.get("framework", {})
    if actual_route == "quantitative":
        if str(fw.get("derivation")) not in lib["framework"]["quantitative_derivation_options"]:
            errors.append("定量理论推导未选定合法方式（1/2/3）")
        if str(fw.get("goal")) not in lib["framework"]["quantitative_goal_options"]:
            errors.append("定量假设检验目标未选定合法类型（1/2/3）")
    else:
        if str(fw.get("qualitative_logic")) not in lib["framework"]["qualitative_logic_options"]:
            errors.append("定性研究逻辑未选定合法模式（1/2/3）")

    # Module 5: analysis
    ana = sel.get("analysis", {})
    if actual_route == "quantitative":
        if str(ana.get("structure")) not in lib["analysis"]["quantitative_structure_options"]:
            errors.append("定量分析结构未选定合法类型（1/2/3）")
    else:
        if str(ana.get("structure")) not in lib["analysis"]["qualitative_structure_options"]:
            errors.append("定性分析章节组织未选定合法方式（1/2）")

    # Module 6: conclusion
    conc = sel.get("conclusion", {})
    if str(conc.get("policy")) not in lib["conclusion"]["policy_options"]:
        errors.append("结论与讨论未选定是否包含政策启示（1/2）")

    # Chapters
    chapters = outline.get("chapters")
    if not isinstance(chapters, list) or len(chapters) < 4:
        errors.append("细纲章节数不足（至少需要4章）")
        return errors

    modules_covered = set()
    for idx, ch in enumerate(chapters, 1):
        title = str(ch.get("title", "")).strip()
        if not title:
            errors.append(f"第{idx}章缺少标题")
        for pat in FORBIDDEN_SECTION_PATTERNS:
            if pat.search(title):
                errors.append(f"第{idx}章标题包含禁止的审计式表述: {title}")
        mod = ch.get("module")
        if isinstance(mod, str) and mod.strip():
            modules_covered.add(mod.strip())
        elif isinstance(mod, list):
            modules_covered.update(str(m).strip() for m in mod if str(m).strip())
        if not str(ch.get("goal", "")).strip():
            errors.append(f"第{idx}章缺少章节论证目标 goal")
        sections = ch.get("sections", [])
        if not isinstance(sections, list) or not sections:
            errors.append(f"第{idx}章缺少分节安排 sections")
            continue
        for s_idx, sec in enumerate(sections, 1):
            stitle = str(sec.get("title", "")).strip()
            if not stitle:
                errors.append(f"第{idx}章第{s_idx}节缺少标题")
            for pat in FORBIDDEN_SECTION_PATTERNS:
                if pat.search(stitle):
                    errors.append(f"第{idx}章第{s_idx}节标题包含禁止的审计式表述: {stitle}")
            paras = sec.get("paragraphs", [])
            if not isinstance(paras, list) or not paras:
                errors.append(f"第{idx}章第{s_idx}节缺少段落任务 paragraphs")

    required_modules = {"problem", "literature", "framework", "method", "analysis", "conclusion"}
    missing = required_modules - modules_covered
    if missing:
        errors.append(f"细纲未覆盖全部核心模块: {', '.join(sorted(missing))}")

    return errors


def render_outline_markdown(outline: dict) -> str:
    """Render validated outline JSON to human-readable Markdown."""
    lib = load_structure_library()["modules"]
    sel = outline.get("selections", {})
    lines = [
        f"# {outline.get('title', '未命名细纲')}（写作b细纲）",
        "",
        f"- **研究路线**：{outline.get('route', '')}",
        f"- **目标篇幅**：约 {outline.get('target_words', '')} 字",
        f"- **全文核心判断**：{outline.get('core_argument', '')}",
        "",
        "## 结构库选项选定",
        "",
    ]

    p = sel.get("problem", {})
    lines.append(f"- **问题提出**：切入方式={p.get('entry')}（{lib['problem']['entry_options'].get(p.get('entry'), '')}）；"
                 f"发问类型={p.get('question_type')}；理论意义={p.get('significance')}。理由：{p.get('reason', '')}")
    l = sel.get("literature", {})
    lines.append(f"- **文献综述**：组织结构={l.get('organization')}（{lib['literature']['organization_options'].get(l.get('organization'), '')}）；"
                 f"贡献位置={l.get('contribution_position')}。理由：{l.get('reason', '')}")
    f = sel.get("framework", {})
    if outline.get("route") == "quantitative":
        lines.append(f"- **理论框架与假设**：推导方式={f.get('derivation')}；假设检验目标={f.get('goal')}。理由：{f.get('reason', '')}")
    else:
        ql = str(f.get("qualitative_logic", ""))
        lines.append(f"- **理论框架**：定性逻辑={ql}（{lib['framework']['qualitative_logic_options'].get(ql, '')}）。理由：{f.get('reason', '')}")
    a = sel.get("analysis", {})
    if outline.get("route") == "quantitative":
        lines.append(f"- **实证分析**：结构={a.get('structure')}。理由：{a.get('reason', '')}")
    else:
        qs = str(a.get("structure", ""))
        lines.append(f"- **经验分析**：章节组织={qs}（{lib['analysis']['qualitative_structure_options'].get(qs, '')}）。理由：{a.get('reason', '')}")
    c = sel.get("conclusion", {})
    lines.append(f"- **结论与讨论**：政策启示={c.get('policy')}（{lib['conclusion']['policy_options'].get(str(c.get('policy', '')), '')}）。理由：{c.get('reason', '')}")

    lines.extend(["", "## 章节与段落递进细纲", ""])
    for idx, ch in enumerate(outline.get("chapters", []), 1):
        lines.append(f"### 第{idx}章 {ch.get('title', '')}（约 {ch.get('target_words', '')} 字）")
        lines.append(f"- **对应模块**：{ch.get('module')}")
        lines.append(f"- **本章论证目标**：{ch.get('goal', '')}")
        if ch.get("transition"):
            lines.append(f"- **向下一章过渡**：{ch.get('transition')}")
        lines.append("")
        for s_idx, sec in enumerate(ch.get("sections", []), 1):
            lines.append(f"#### {idx}.{s_idx} {sec.get('title', '')}")
            if sec.get("goal"):
                lines.append(f"- 本节目标：{sec.get('goal')}")
            for p_idx, para in enumerate(sec.get("paragraphs", []), 1):
                if isinstance(para, dict):
                    task = para.get("task", "")
                    sources = "、".join(para.get("sources", []))
                    extra = f" [依据：{sources}]" if sources else ""
                    lines.append(f"  {p_idx}. {task}{extra}")
                else:
                    lines.append(f"  {p_idx}. {para}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def save_outline(work_dir: str | Path, outline: dict) -> dict:
    """Validate and freeze outline JSON + Markdown."""
    work = Path(work_dir).resolve()
    brief = load_json(work / "clean_brief.json")
    errors = validate_outline(outline, route=brief["route"])
    result = {"status": "passed" if not errors else "invalid", "errors": errors}
    if not errors:
        json_path = write_json(work / "outline.json", outline)
        md_path = work / "细纲.md"
        md_path.write_text(render_outline_markdown(outline), encoding="utf-8")
        result["outline_json"] = str(json_path)
        result["outline_md"] = str(md_path)
        result["outline_sha256"] = sha256_file(json_path)
    write_json(work / "outline_check.json", result)
    return result
