"""Stage 1 of writing_b (b.3): select concrete structure_library options and build outline."""
from __future__ import annotations

import re
from pathlib import Path

from ingest import STRUCTURE_LIB, load_json, sha256_file, write_json

FORBIDDEN_SECTION_PATTERNS = [
    re.compile(r"证据缺项|核验门槛|核查门槛|材料缺口|可证边界|可证范围|未核实|仍未知|研究边界|资料边界|从核心概念推演[一二三四五六七八九十\d]+个"),
]
QUAL_PROPOSITION_LIST_RE = re.compile(r"命题\s*[1-9一二三四五六七八九十]|假设\s*[1-9一二三四五六七八九十]|\bH[1-9]\b")
METHOD_DEFENSIVE_RE = re.compile(
    r"需要明确说明的是|需要特别说明的是|覆盖有限|严格立足于|严格限定在|仅立足于|仅限于[^，。；\n]{0,16}所记录|可见分工|可见安排"
)
QUAL_ENUM_TASK_RE = re.compile(
    r"^\s*(?:第[一二三四五六七八九十1-9][条种个类层]|首先[，,：:]|其次[，,：:]|再次[，,：:]|最后[，,：:])"
)


def load_structure_library(route=None) -> dict:
    lib = load_json(STRUCTURE_LIB)
    return qualitative_structure(lib) if route == "qualitative" else lib


def qualitative_structure(lib: dict) -> dict:
    """Adapt a freshly loaded library for qualitative writing only."""
    lib["usage"] = "先从文献与经验之间提出解释，再选择适合展开论证的结构和篇幅。"
    modules = lib["modules"]
    lit = modules["literature"]
    lit["goal"] = "让后一组研究回应前一组留下的问题，最后共同评述各组解释合起来仍待解释的关系。"
    lit["grouping_requirements"]["within_group_logic"] = [
        "围绕实质判断组织段落，交代适用条件。分歧、互补或延伸按文献实际关系展开。",
        "说明另一组研究的发现怎样改变前一组判断。避免按组各报一个空白。"]
    fw = modules["framework"]
    fw["goal"] = "从共同评述提出的疑问推导解释，说明它改变了已有解释的哪一步。"
    fw["forbidden"][1] = "分析层次需要明确的推导依据，不能仅凭材料分组确定。"
    fw["qualitative_derivation_options"]["4"] = "跨研究推导：将一项研究的发现带入另一项解释，重新判断其前提、过程或适用条件。"
    fw["qualitative_concept_anchored_steps"] = [
        "提出解释关系，选择能说清关系的概念。已有概念足够时直接沿用。",
        "交代推导依据及另一种合理解释，说明两种解释在什么情形下会有不同理解。",
        "分析层次用来组织追问。实质发现、例外及解释的修正由经验章节展开。"]
    ana = modules["analysis"]
    ana["qualitative_structure_options"]["3"] = "围绕同一关系作跨案或跨层次比较，允许数章共同回答一个问题。"
    ana["rules"] = ["仅结构1按层对应。结构2沿时间展开，结构3按比较展开。",
                    "用人物行动和事件过程检验解释，遇到反例可以改变原判断。"]
    ana["qualitative_internal_steps"][-1] = "说明对照后哪些理解得以保留、深化或需要调整，引出尚待解释的问题。"
    return lib


def qualitative_instruction(target_words: int) -> str:
    return f"""围绕 clean_brief.research_question 生成社会学论文细纲。研究问题、事实和来源保持不变。
先读文献与经验，再定框架和章节。比较不同解释时保留既有研究中最有说服力的版本，不把作者未讨论的关系当成作者否定的关系。design_summary 中的设计事实沿用，分析维度与 provisional_explanations 仅供比较，可合并、调整或放弃。
从最接近的研究出发，准确说明已有解释在什么条件下成立。用另一组研究的发现重新审视这一解释：它补充了哪个条件、改变了哪一步推断，还是提出了不同解释？据此指出尚待解释的具体关系。摘要只支持其明确陈述的内容，区分原文判断与本文推论。
把可能的解释放回同一批材料比较，留意哪段经历会使判断不同。优先选择既能解释关键事实又能推进原有认识的主线。换地区、换对象或并列几种理论本身不构成贡献。若已有解释已经适用，就说明材料澄清了什么过程或边界，无需虚构冲突或创新。
在 selections.literature.reason 标明关键文献的作者和年份，概括最接近的解释及共同评述，在 selections.framework.reason 说明本文如何接续该疑问及为何选择这一解释。把这层联系落实到综述末段和框架首段的段落任务。core_argument 是待展开的中心判断，core_concept 可沿用既有概念，framework_layers 用 layer 和 derivation 记录至少两个相关的分析问题及推导。引言提出疑问，框架推导关系，把个案结局和实质发现留给经验分析。
再选 structure_library 的选项，含 framework.qualitative_logic、framework.derivation_mode 和 analysis.structure。按既有比例分配约 {target_words} 字，综述与框架合计24%–34%。综述分2–3节。方法交代取材与分析。经验章先讲清行动和互动，再用比较推进或修正解释。结论回到共同评述。
只输出合法 JSON，包含 title, route, target_words, core_concept, framework_layers, core_argument, selections, chapters。"""


def build_outline_request(work_dir: str | Path, *, target_words: int = 14000) -> dict:
    """Build a clean, concise outline generation request driven by structure_library v3 (b.3)."""
    work = Path(work_dir).resolve()
    brief = load_json(work / "clean_brief.json")
    route = brief["route"]
    lib = load_structure_library(route)

    compact_brief = dict(brief)
    compact_brief["raw_case_texts"] = [
        {"file": row["file"], "chars": row["chars"], "excerpt": row["text"][:1500]}
        for row in brief.get("raw_case_texts", [])
    ]

    if route == "qualitative":
        compact_brief["provisional_explanations"] = compact_brief.pop("propositions_or_hypotheses", [])
        instruction = qualitative_instruction(target_words)
    else:
        instruction = (
            "你是社会学论文写作者。请严格依据给定的 structure_library（结构库 b.3）和 clean_brief（已定研究问题、研究思路、文献与经验材料），"
            "先为每个模块从结构库中选定最贴合本课题的具体选项，再输出完整、逻辑递进的论文细纲（JSON）。\n"
            "要求：\n"
            "1. 严格服从已定研究问题，不擅自改题；按结构库给定板块占比分配各章目标字数，确保文献综述与分析框架合计占全篇约 24%–34%。\n"
            "2. 文献综述必须拆分为 2–3 个独立小节（每组一个核心议题，每节安排 3–5 段，在每组内部展开同意、反对、继承、并列等文献关系），不得压进单个小节。\n"
            "3. 若为定性研究，必须填写 core_concept（核心概念）、selections.framework.derivation_mode（概念推演方式 1/2/3）与 framework_layers（从核心概念一步步推演出的各分析层次列表）；"
            "分析框架只做一次清晰概念界定并交代推演过程，禁止凭空宣布“拆为三层”，禁止写成定量式的“命题1、命题2、命题3”编号清单。\n"
            "4. 框架推演出几层，后文经验分析就严格拆成对应的几个独立章节（或同一分析章下的对应几个平行大节），做到一层对一点。\n"
            "5. 定性经验分析的每一个点内部必须按四步递进推演安排段落：先把核心事情经过说清楚 -> 从事实过程推出第一层机制 -> 带入对照事件逐层推出条件分化与边界 -> 收束本层并过渡到下一点；"
            "禁止在一个分析节里用“第一条路径/第二条路径”“第一种回应/第二种回应”“首先/其次/最后”这种先贴标签再塞案例的平铺罗列。\n"
            "6. 方法部分只写对象选择、资料收集、适用性与编码方式，禁止单设“研究边界/资料边界”小节，禁止写“覆盖有限、本文严格立足于……”之类的防御性免责话术；章节与小节标题须凝练学术，避免口语问句或“从核心概念推演三个分析层次”之类说明书式标题；不要使用比喻或拟人。\n"
            f"7. 目标全文字数约 {target_words} 字。\n"
            "只输出一个合法 JSON 对象，包含 title, route, target_words, core_concept, framework_layers, core_argument, selections, chapters。"
        )
    request = {
        "stage": "writing_b3_outline",
        "route": route,
        "target_words": target_words,
        "instruction": instruction,
        "structure_library": lib,
        "clean_brief": compact_brief,
    }
    write_json(work / "outline_request.json", request)
    return request


def _chapter_modules(ch: dict) -> set[str]:
    mod = ch.get("module")
    if isinstance(mod, str) and mod.strip():
        return {mod.strip()}
    if isinstance(mod, list):
        return {str(m).strip() for m in mod if str(m).strip()}
    return set()


def validate_outline(outline: dict, route: str | None = None) -> list[str]:
    """Deterministically validate structure_library v3 selections, concept derivation, 1-to-1 mapping, and ratios."""
    errors: list[str] = []
    actual_route = route or outline.get("route") or "qualitative"
    lib = load_structure_library(actual_route)["modules"]
    if actual_route not in {"qualitative", "quantitative"}:
        errors.append(f"不支持的研究路线: {actual_route}")

    if not str(outline.get("title", "")).strip():
        errors.append("缺少论文标题 title")
    if not str(outline.get("core_argument", "")).strip():
        errors.append("缺少全文核心判断 core_argument")

    fw_layers = outline.get("framework_layers")
    if actual_route == "qualitative":
        if not str(outline.get("core_concept", "")).strip():
            errors.append("定性细纲必须声明紧扣分析框架的核心概念 core_concept")
        if not isinstance(fw_layers, list) or len(fw_layers) < 2:
            errors.append("定性细纲必须填写从核心概念推演出的 framework_layers（至少 2 层）")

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
        if str(fw.get("derivation_mode")) not in lib["framework"]["qualitative_derivation_options"]:
            errors.append("定性分析框架未选定合法的概念推演方式 derivation_mode（1/2/3/4）")

    # Module 5: analysis
    ana = sel.get("analysis", {})
    if actual_route == "quantitative":
        if str(ana.get("structure")) not in lib["analysis"]["quantitative_structure_options"]:
            errors.append("定量分析结构未选定合法类型（1/2/3）")
    else:
        if str(ana.get("structure")) not in lib["analysis"]["qualitative_structure_options"]:
            errors.append("定性分析章节组织未选定合法方式（1/2/3）")

    # Module 6: conclusion
    conc = sel.get("conclusion", {})
    if str(conc.get("policy")) not in lib["conclusion"]["policy_options"]:
        errors.append("结论与讨论未选定是否包含政策启示（1/2）")

    chapters = outline.get("chapters")
    if not isinstance(chapters, list) or len(chapters) < 4:
        errors.append("细纲章节数不足（至少需要4章）")
        return errors

    modules_covered = set()
    lit_section_count = 0
    lit_fw_words = 0
    total_target_words = 0
    analysis_chapters: list[dict] = []

    for idx, ch in enumerate(chapters, 1):
        title = str(ch.get("title", "")).strip()
        if not title:
            errors.append(f"第{idx}章缺少标题")
        for pat in FORBIDDEN_SECTION_PATTERNS:
            if pat.search(title):
                errors.append(f"第{idx}章标题包含禁止的审计/边界表述: {title}")
        mods = _chapter_modules(ch)
        modules_covered.update(mods)
        if "analysis" in mods:
            analysis_chapters.append(ch)

        ch_words = ch.get("target_words") or 0
        if isinstance(ch_words, (int, float)) and ch_words > 0:
            total_target_words += ch_words
            if mods & {"literature", "framework"}:
                lit_fw_words += ch_words

        if not str(ch.get("goal", "")).strip():
            errors.append(f"第{idx}章缺少章节论证目标 goal")
        sections = ch.get("sections", [])
        if not isinstance(sections, list) or not sections:
            errors.append(f"第{idx}章缺少分节安排 sections")
            continue

        # Count literature sections
        if "literature" in mods and "framework" not in mods:
            lit_section_count += len(sections)
        elif "literature" in mods and "framework" in mods:
            lit_in_ch = sum(
                1 for sec in sections
                if sec.get("role") == "literature" or (sec.get("role") != "framework" and "框架" not in str(sec.get("title", "")))
            )
            lit_section_count += lit_in_ch

        for s_idx, sec in enumerate(sections, 1):
            stitle = str(sec.get("title", "")).strip()
            if not stitle:
                errors.append(f"第{idx}章第{s_idx}节缺少标题")
            for pat in FORBIDDEN_SECTION_PATTERNS:
                if pat.search(stitle):
                    errors.append(f"第{idx}章第{s_idx}节标题包含禁止的审计/边界表述: {stitle}")
            if actual_route == "qualitative" and QUAL_PROPOSITION_LIST_RE.search(stitle):
                errors.append(f"定性细纲禁止使用定量式命题编号标题: {stitle}")
            paras = sec.get("paragraphs", [])
            if not isinstance(paras, list) or not paras:
                errors.append(f"第{idx}章第{s_idx}节缺少段落任务 paragraphs")
                continue

            enum_task_hits = 0
            for para in paras:
                ptxt = para.get("task", "") if isinstance(para, dict) else str(para)
                if actual_route == "qualitative" and QUAL_PROPOSITION_LIST_RE.search(ptxt):
                    errors.append(f"定性细纲禁止使用定量式命题清单表述（{stitle}）: {ptxt[:40]}")
                if "method" in mods and METHOD_DEFENSIVE_RE.search(ptxt):
                    errors.append(f"方法章禁止防御性免责表述（{stitle}）: {ptxt[:40]}")
                if actual_route == "qualitative" and "analysis" in mods and QUAL_ENUM_TASK_RE.search(ptxt):
                    enum_task_hits += 1
            if enum_task_hits >= 2:
                errors.append(f"定性经验分析细纲禁止分点贴标签罗列（{stitle} 出现 {enum_task_hits} 段连续枚举开头）")

    required_modules = {"problem", "literature", "framework", "method", "analysis", "conclusion"}
    missing = required_modules - modules_covered
    if missing:
        errors.append(f"细纲未覆盖全部核心模块: {', '.join(sorted(missing))}")

    if lit_section_count < 2:
        errors.append(f"文献综述必须拆分为至少2个独立分组小节（当前仅 {lit_section_count} 节）")

    if actual_route == "qualitative" and isinstance(fw_layers, list) and len(fw_layers) >= 2:
        layer_n = len(fw_layers)
        if str(ana.get("structure")) == "1":
            ch_n = len(analysis_chapters)
            sec_n = len(analysis_chapters[0].get("sections", [])) if ch_n == 1 else -1
            if ch_n != layer_n and sec_n != layer_n:
                errors.append(
                    f"定性框架推演出 {layer_n} 层，后文经验分析应一一对应设为 {layer_n} 个独立章节"
                    f"（或单分析章下 {layer_n} 个平行大节），当前为 {ch_n} 章"
                )

    if total_target_words > 0:
        lf_ratio = lit_fw_words / total_target_words
        if lf_ratio < 0.22:
            errors.append(f"文献综述与分析框架目标篇幅占比过低（{lf_ratio*100:.1f}%，建议 24%–34%，最低不低于 22%）")

    return errors


def render_outline_markdown(outline: dict) -> str:
    """Render validated outline JSON to human-readable Markdown."""
    lib = load_structure_library(outline.get("route", "qualitative"))["modules"]
    sel = outline.get("selections", {})
    total_w = sum(ch.get("target_words", 0) for ch in outline.get("chapters", []) if isinstance(ch.get("target_words"), (int, float)))
    lines = [
        f"# {outline.get('title', '未命名细纲')}（写作b.3细纲）",
        "",
        f"- **研究路线**：{outline.get('route', '')}",
        f"- **目标篇幅**：约 {outline.get('target_words', total_w)} 字",
    ]
    if outline.get("core_concept"):
        lines.append(f"- **核心概念**：{outline.get('core_concept')}")
    lines.append(f"- **全文核心判断**：{outline.get('core_argument', '')}")

    fw_layers = outline.get("framework_layers")
    if isinstance(fw_layers, list) and fw_layers:
        heading = "分析问题与推导依据" if outline.get("route") == "qualitative" else "核心概念推演出的分析层次（与经验分析一一对应）"
        lines.extend(["", f"## {heading}", ""])
        for i, item in enumerate(fw_layers, 1):
            if isinstance(item, dict):
                lines.append(f"{i}. **{item.get('layer', '')}**：{item.get('derivation', '')}")
            else:
                lines.append(f"{i}. {item}")

    lines.extend(["", "## 结构库选项选定（b.3）", ""])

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
        dm = str(f.get("derivation_mode", ""))
        lines.append(
            f"- **理论框架**：定性逻辑={ql}（{lib['framework']['qualitative_logic_options'].get(ql, '')}）；"
            f"概念推演方式={dm}（{lib['framework']['qualitative_derivation_options'].get(dm, '')}）。理由：{f.get('reason', '')}"
        )
    a = sel.get("analysis", {})
    if outline.get("route") == "quantitative":
        lines.append(f"- **实证分析**：结构={a.get('structure')}。理由：{a.get('reason', '')}")
    else:
        qs = str(a.get("structure", ""))
        lines.append(f"- **经验分析**：章节组织={qs}（{lib['analysis']['qualitative_structure_options'].get(qs, '')}）。理由：{a.get('reason', '')}")
    c = sel.get("conclusion", {})
    lines.append(f"- **结论与讨论**：政策启示={c.get('policy')}（{lib['conclusion']['policy_options'].get(str(c.get('policy', '')), '')}）。理由：{c.get('reason', '')}")

    lines.extend(["", "## 篇幅分布规划", ""])
    for idx, ch in enumerate(outline.get("chapters", []), 1):
        cw = ch.get("target_words", 0)
        pct = f"（{cw / total_w * 100:.1f}%）" if total_w and cw else ""
        lines.append(f"- 第{idx}章 {ch.get('title', '')}：约 {cw} 字{pct}［模块：{ch.get('module')}］")

    lines.extend(["", "## 章节与段落递进细纲", ""])
    for idx, ch in enumerate(outline.get("chapters", []), 1):
        lines.append(f"### 第{idx}章 {ch.get('title', '')}（约 {ch.get('target_words', '')} 字）")
        lines.append(f"- **对应模块**：{ch.get('module')}")
        lines.append(f"- **本章论证目标**：{ch.get('goal', '')}")
        if ch.get("transition"):
            lines.append(f"- **向下一章过渡**：{ch.get('transition')}")
        lines.append("")
        for s_idx, sec in enumerate(ch.get("sections", []), 1):
            role_tag = f"［{sec.get('role')}］" if sec.get("role") else ""
            lines.append(f"#### {idx}.{s_idx} {sec.get('title', '')}{role_tag}")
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
