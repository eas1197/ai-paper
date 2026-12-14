"""Stage 2 of writing_b (b.3): draft from outline + language_library + deterministic checks.

No LLM text-review stage. Deterministic checks enforce:
- Citation and reference consistency against frozen source ledger
- No leaked internal IDs
- No hard audit terms OR soft defensive disclaimers (including method-section pre-emptive disclaimers)
- No "研究边界 / 资料边界" method headings
- No author-led or study-led opening sentences
- No review cliches ("现有研究都忽略了", "本文填补了空白")
- In qualitative route: no quantitative-style numbered proposition lists ("命题1/命题2/假设1/H1")
- In qualitative empirical analysis: no flat parallel label-case enumeration ("第一条路径/第二条路径", "第一种回应/第二种回应", "首先/其次/最后")
- Chapter word distribution report
"""
from __future__ import annotations

import re
from pathlib import Path

from ingest import FORMAL_RANGE, LANGUAGE_LIB, load_json, sha256_file, write_json

INTERNAL_ID_RE = re.compile(
    r"\b(?:A_[0-9a-f]{12,}|T_[0-9a-f]{12,}|M\d{2,3}|D[1-9]\b|E0?\d\b|MAT_\d{3})\b"
)
AUDIT_GLOBAL_RE = re.compile(
    r"仍未知|依然未知|均未知|未知[。；，,]|据称|(?<!之)所称(?!赞)|据[^，。；\n]{1,12}转述"
    r"|未能确认|无法判断|尚不能证明|无法归于|仍未核实|尚未核实|值得进一步核查"
    r"|需要明确说明的是|需要特别说明的是|覆盖有限|严格立足于|严格限定在|仅立足于"
    r"|仅限于[^，。；\n]{0,16}所记录|可见分工|可见安排"
)
AUDIT_NON_LIMIT_RE = re.compile(r"未明[。；，]|尚不清楚|仍未确定|仍缺[^，。；\n]{0,12}记录")
FORBIDDEN_HEADING_RE = re.compile(r"研究边界|资料边界|可证范围|证据缺项|核验门槛|核查门槛|材料缺口|从核心概念推演[一二三四五六七八九十\d]+个")
SCAFFOLD_META_RE = re.compile(
    r"直接从概念的[^，。；\n]{0,10}推演而来|由概念的[^，。；\n]{0,10}推演而出|顺着概念的[^，。；\n]{0,10}自然延伸出来"
    r"|完成第[一二三四]层推演|第[一二三四]层推演便|生出一个自然的问题|答案立刻清晰起来|读者或许会产生一种错觉|摆到[^，。；\n]{1,10}旁边做对照"
)
REVIEW_CLICHE_RE = re.compile(
    r"现有研究都忽略了|已有研究都忽略了|学界普遍忽略了|本文填补了[^，。；\n]{0,12}空白"
    r"|填补了国内[^，。；\n]{0,12}空白|填补了该领域[^，。；\n]{0,12}空白|错误地认为|错误地使用了"
)
QUAL_PROPOSITION_LIST_RE = re.compile(r"命题\s*[1-9一二三四五六七八九十]|假设\s*[1-9一二三四五六七八九十]|\bH[1-9]\b")
QUAL_ANALYSIS_ENUM_NUM_RE = re.compile(r"^\s*第[一二三四五六七八九十1-9][条种个类层]")
QUAL_ANALYSIS_ENUM_SEQ_RE = re.compile(r"^\s*(?:首先|其次|再次|最后)[，,：:]")
AUTHOR_LED_ZH_RE = re.compile(
    r"(?:^|[。！？；;\n])\s*(?:根据|据|正如|按照|基于)?([一-龥]{2,4}(?:等|、\s*[一-龥]{2,4}|与[一-龥]{2,4})?)[（(](?:18|19|20)\d{2}[a-z]?[）)]"
    r"(?:\s*(?:指出|认为|发现|提出|强调|区分|表明|论证|讨论|分析|界定|概括|总结|考察|研究|证实|揭示|说明))"
)
AUTHOR_LED_EN_RE = re.compile(
    r"(?:^|[。！？；;\n])\s*(?:根据|据|正如|按照|基于)?([A-Z][A-Za-z\-]+(?:\s*(?:&|and|与|和)\s*[A-Z][A-Za-z\-]+|\s+et\s+al\.)?)\s*[（(](?:18|19|20)\d{2}[a-z]?[）)]"
    r"(?:\s*(?:指出|认为|发现|提出|强调|区分|表明|论证|讨论|分析|界定|概括|总结|考察|研究|证实|揭示|说明))"
)
STUDY_LED_RE = re.compile(
    r"(?:^|[。！？；;\n])\s*(?:另一项|一项|某项|已有|既有|多项|若干|先前|早期|近期|相关|国外|国内|西方|本土)"
    r"(?:关于[^，。；\n]{1,20}的)?(?:研究|调查|实验|学者|文献)(?:也|则|又|还|均|普遍|进一步)?(?:表明|显示|发现|指出|认为|提出|区分|证实|揭示)"
)
CITATION_RE = re.compile(r"[（(]([^（）()]+)[）)]")
CITATION_LOCATOR_RE = re.compile(
    r"^(?P<base>.+?)\s*(?:[,，:：]\s*(?:第\s*\d+(?:[—–\-]\d+)?\s*页)|[,，]\s*p{1,2}\.\s*\d+(?:[—–\-]\d+)?|[:：]\s*\d+(?:[—–\-]\d+)?)$",
    re.I,
)


def load_language_library() -> dict:
    return load_json(LANGUAGE_LIB)


def _without_editorial_notes(value):
    if isinstance(value, dict):
        return {key: _without_editorial_notes(item) for key, item in value.items()
                if key != "editorial_notes"}
    if isinstance(value, list):
        return [_without_editorial_notes(item) for item in value]
    return value


def build_draft_request(work_dir: str | Path) -> dict:
    """Build a clean, concise full-manuscript drafting request from outline + language_library (b.3)."""
    work = Path(work_dir).resolve()
    brief = load_json(work / "clean_brief.json")
    outline = load_json(work / "outline.json")
    lang = load_language_library()

    qualitative = brief["route"] == "qualitative"
    if not qualitative:
        lang["rules"].pop("qualitative_outline_to_prose", None)
        lang["rules"].pop("academic_register", None)
    if qualitative:
        outline = _without_editorial_notes(outline)
        analysis_style = ""
        if outline.get("heading_policy") == "qualitative_academic_v1":
            from outline_b import TITLE_RULE
            analysis_style = TITLE_RULE + lang["rules"]["academic_register"] + "\n"
        else:
            lang["rules"].pop("academic_register", None)
        # Keep the research record intact. Only the selected outline guides the prose.
        brief = {k: v for k, v in brief.items() if k != "propositions_or_hypotheses"}
        analysis_guidance = analysis_style + (
            "先从各节 composition_note 理解问题怎样沿着事实与发现展开，再读 argument_units 的 purpose、development 和 sources。旧 paragraphs 与 task 仍按原材料理解。一个单元可以跨多个自然段，作者可拆分、合并或调整叙述顺序。连续交代背景、经历或文献后可以集中分析。自然段须与上下文有实质联系，无须每段独立得出结论。不要复述写作指令或用过渡语替代推理，可结合材料深化解释。\n"
            "5. 按细纲分节与篇幅写作。沿 selections.literature.reason 和 framework.reason 的实质关系展开，"
            "综述末段说清已有解释共同留下的疑问，框架开头直接回应，区分文献原意与本文推论。"
            "不复述选项、字段或论证计划。设计摘要只提供研究背景与方法，解释以细纲和材料为准。\n"
            "6. 经验章按选定结构展开，仅分层结构逐层对应。先写清人物、场景和行动，"
            "让对照与例外推进或修正判断。结论交代原有认识发生了什么变化。\n"
        )
    else:
        analysis_guidance = (
            "5. 严格遵守细纲的分节与篇幅分布：文献综述按 2–3 个分组小节展开组内逻辑关系；"
            "按细纲推导研究假设，保留原有假设及检验设计。\n"
            "6. 依照既定实证策略，用实际估计结果、组间差异或检验结果说明各假设得到何种支持，"
            "区分理论预期与实证发现，不把检验目标写成结果。"
            "以下案例写法仅适用于细纲另列的定性分析，不套用于定量论证："
            "定性分析框架只做一次清晰核心概念界定，并从概念本身一步步推演出各分析层次（禁止写成“命题1、命题2”清单，也禁止凭空宣布拆为三层）。"
            "经验分析与框架层次一一对应；每一个分析点内部必须按四步推演推进（先把核心事情经过说清楚 -> 推出第一层机制 -> 带入对照案例逐层推出条件分化 -> 收束过渡），"
            "禁止在一个分析节里连续用“第一条路径是/第二条路径是”“第一种回应是/第二种回应是”“首先/其次/最后”平铺罗列案例。\n"
        )
    if qualitative and outline.get("logic_plan"):
        analysis_guidance = analysis_guidance[:analysis_guidance.index("6. 经验章")] + (
            "6. 以 logic_plan 为全文依据。问题提出落在一个清楚的问题上，结论开头直接给出经过材料检验的回答，"
            "并说明它怎样修正综述中最接近的解释。把初拟回答视为可修正的判断。"
            "综述结束时评议已有解释的适用条件和推断困难。框架由此推导各维度，"
            "每个维度按次序对应一个独立经验章。沿用细纲章名和框架节名，按中文序号编号。"
            "经验中充分写出行动、回应和转折，后一章接续前一章尚待说明的关系。"
            "保留原话、场景和必要的解释篇幅，不用固定步骤切割段落。\n"
        )
        if FORMAL_RANGE[0] <= outline.get("target_words", 0) <= FORMAL_RANGE[1]:
            analysis_guidance += "有效正文16,000—20,000字符，依细纲配置展开。\n"
    instruction = (
        "请严格按照 outline（已审定细纲 b.3）、clean_brief（已冻结的文献与一手案例材料）和 language_library（语言库 v2）撰写完整学术论文。\n"
        "依照语言库 rules.outline_to_prose 落实完整细纲。task、goal、transition、reason 等字段中，"
        "同一句可能同时包含学术内容和写作动作。保留核心问题、论证关系与各段承担的具体内容，"
        "对照原材料准确写出事实、原话、引证、数字和方法。写作动作只执行，不写进标题、提要或正文，"
        "不可整段舍弃，也不可换词复述任务。用文献解释之间的关系、人物行动、事实差异或实证结果完成比较和衔接。\n"
        "格式与论证要求：\n"
        "1. 第一行使用 `# 论文标题`。\n"
        "2. 第二部分使用 `## 内容提要`，撰写 300—450 字提要，概括研究问题、方法与案例、核心发现及理论意义，提要内不加括号引注。\n"
        "3. 紧随其后一行写 `**关键词**：词1；词2；词3；词4`。\n"
        "4. 正文一级标题使用 `## 一、...`，二级标题使用 `### （一）...`，三级标题使用 `#### 1. ...`。\n"
    ) + analysis_guidance + (
        "7. 方法部分按原研究设计写作。定性只讲对象选择、资料收集、适用性与编码方式，定量保留数据来源、样本筛选、变量测量、实证策略与模型设定。"
        "不设“研究边界”小节，不提前写免责声明；研究局限只在结论最后一段简短中性交代。\n"
        "8. 文中引用文献或材料时，用括号括注对应 marker（如`（陈鹏，2016）`），多条用中文分号分隔；同时提供结构化 references 数组。\n"
        "9. 严格遵守语言库：保持适度学术书面语（既不过于口语直白，也不堆砌晦涩抽象词）、言辞平和、零比喻拟人、零硬审计与软免责套话、零作者/研究载体开头；章节与小节标题凝练概括核心概念或机制，框架推演与经验递进自然融入实质论证，禁止直白写出“第一层逻辑从概念前半段推演而来”“由此完成第几层推演”等暴露写作结构的元话语。\n"
        "输出 JSON 对象：包含 manuscript（完整 Markdown 正文，末尾不重复写参考文献清单）和 references（数组）。"
    )
    request = {
        "stage": "writing_b3_draft",
        "route": brief["route"],
        "instruction": instruction,
        "language_library": lang,
        "outline": outline,
        "clean_brief": brief,
    }
    write_json(work / "draft_request.json", request)
    return request


def _strip_locator(key: str) -> str:
    m = CITATION_LOCATOR_RE.fullmatch(key.strip())
    return m.group("base").strip() if m else key.strip()


def _is_analysis_chapter(chapter_title: str, outline: dict) -> bool:
    """Identify whether an H2 chapter belongs to the empirical analysis module."""
    clean = re.sub(r"^[一二三四五六七八九十\d]+[、.\s]+", "", chapter_title).strip()
    for ch in outline.get("chapters", []):
        otitle = str(ch.get("title", "")).strip()
        mod = ch.get("module")
        mods = {mod} if isinstance(mod, str) else set(mod or [])
        if otitle and (otitle == clean or otitle in clean or clean in otitle):
            return "analysis" in mods
    non_analysis_tokens = ("问题", "引言", "绪论", "文献", "综述", "框架", "理论", "方法", "研究设计", "案例介绍", "事件资料", "结论", "讨论")
    return not any(tok in clean for tok in non_analysis_tokens)


def _length_report(outline, chapter_chars, body_chars, warnings):
    from outline_b import _chapter_modules, load_structure_library
    plan = outline.get("chapters", [])
    target = outline.get("target_words") or sum(ch.get("target_words", 0) for ch in plan)
    lo, hi = FORMAL_RANGE if outline.get("logic_plan") else (14000, 20000)
    if target and not lo <= target <= hi:
        lo, hi = round(target * .8), round(target * 1.2)
    if not lo <= body_chars <= hi:
        warnings.append(f"正文 {body_chars} 字符，建议范围 {lo}–{hi}")
    if target and abs(body_chars-target) > .15 * target:
        warnings.append(f"正文偏离细纲目标 {target} 超过15%")
    ratios = load_structure_library(outline.get("route"))["section_distribution_ratio"]
    def key(s):
        return re.sub(r"^(?:第?[一二三四五六七八九十百\d]+[章节、.． ]+)", "", s.strip()).strip()
    lookup = {key(ch["title"]): ch for ch in plan}
    totals = {}
    report = []
    seen = set()
    for title, chars in chapter_chars.items():
        ch = lookup.get(key(title))
        pct = 100 * chars / max(1, body_chars)
        report.append(dict(chapter=title, chars=chars, ratio_pct=round(pct, 1),
                           target_words=ch.get("target_words") if ch else None))
        if not ch:
            warnings.append(f"未匹配细纲章节：{title}")
            continue
        seen.add(key(title))
        mods = _chapter_modules(ch)
        if len(mods) == 1:
            mod = next(iter(mods))
            totals[mod] = totals.get(mod, 0) + chars
        if mods & {"literature", "framework"}:
            totals["literature_plus_framework"] = totals.get("literature_plus_framework", 0) + chars
    for missing in sorted(lookup.keys() - seen):
        warnings.append(f"缺少计划章节：{missing}")
    for name, count in totals.items():
        if name in ratios:
            low, high = ratios[name]
            share = count / max(body_chars, 1)
            if not low <= share <= high:
                warnings.append(f"{name} 占比 {share:.1%}，建议 {low:.0%}–{high:.0%}")
    return report, {k: round(v * 100 / max(body_chars, 1), 2) for k, v in totals.items()}


def check_manuscript(work_dir: str | Path, markdown_text: str, references: list[dict]) -> dict:
    """Run deterministic bottom-line checks (no LLM review)."""
    work = Path(work_dir).resolve()
    ledger = load_json(work / "source_ledger.json")
    brief = load_json(work / "clean_brief.json") if (work / "clean_brief.json").is_file() else {}
    outline = load_json(work / "outline.json") if (work / "outline.json").is_file() else {}
    route = brief.get("route") or outline.get("route") or "qualitative"

    errors: list[str] = []
    warnings: list[str] = []

    valid_ids = {
        row["source_id"]
        for bucket in ("literature", "theories", "materials")
        for row in ledger.get(bucket, [])
    }

    marker_map: dict[str, dict] = {}
    for idx, ref in enumerate(references, 1):
        sid = str(ref.get("source_id", "")).strip()
        marker = str(ref.get("marker", "")).strip(" （）()")
        entry = str(ref.get("entry", "")).strip()
        if not sid or sid not in valid_ids:
            errors.append(f"references[{idx}] source_id 未命中冻结来源池: {sid}")
        if not marker or not entry:
            errors.append(f"references[{idx}] 缺少 marker 或 entry")
        if marker in marker_map:
            errors.append(f"references 存在重复 marker: {marker}")
        marker_map[marker] = ref

    lines = markdown_text.splitlines()
    non_empty = [ln.strip() for ln in lines if ln.strip()]
    if not non_empty or not non_empty[0].startswith("# "):
        errors.append("正文首行必须为 `# 论文标题`")
    if "## 内容提要" not in markdown_text and "## 摘要" not in markdown_text:
        errors.append("缺少 `## 内容提要` 或 `## 摘要`")
    if not re.search(r"(?:^|\n)(?:\*\*)?关键词(?:\*\*)?[：:]", markdown_text):
        errors.append("缺少 `关键词：` 行")

    current_section = ""
    current_sub = ""
    abstract_lines: list[str] = []
    chapter_chars: dict[str, int] = {}
    body_chars = 0
    used_markers: set[str] = set()
    # Track parallel enumeration inside each qualitative analysis section/subsection
    analysis_section_buckets: dict[str, list[tuple[int, str]]] = {}

    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if stripped.startswith("## "):
            current_section = stripped[3:].strip()
            current_sub = ""
            if FORBIDDEN_HEADING_RE.search(current_section):
                errors.append(f"第{lineno}行 禁止的章节标题（防御/边界/审计）: {current_section}")
            if current_section not in {"内容提要", "摘要", "关键词", "参考文献", "References"}:
                chapter_chars.setdefault(current_section, 0)
            continue
        if stripped.startswith("### "):
            current_sub = stripped[4:].strip()
            if FORBIDDEN_HEADING_RE.search(current_sub):
                errors.append(f"第{lineno}行 禁止的小节标题（防御/边界/审计）: {current_sub}")
            continue
        if stripped.startswith("# "):
            continue
        if current_section in {"内容提要", "摘要"}:
            if not re.match(r"^(?:\*\*)?关键词", stripped):
                abstract_lines.append(stripped)
        elif current_section not in {"参考文献", "References"} and not stripped.startswith("#"):
            cnt = len(re.sub(r"\s+", "", stripped))
            body_chars += cnt
            if current_section in chapter_chars:
                chapter_chars[current_section] += cnt
            if route == "qualitative" and stripped and not stripped.startswith("|") and _is_analysis_chapter(current_section, outline):
                bucket_key = f"{current_section} / {current_sub}" if current_sub else current_section
                analysis_section_buckets.setdefault(bucket_key, []).append((lineno, stripped))

        for m in INTERNAL_ID_RE.finditer(raw):
            errors.append(f"第{lineno}行 泄露内部编号: {m.group(0)}")
        for m in AUDIT_GLOBAL_RE.finditer(raw):
            errors.append(f"第{lineno}行 含禁止的防御/审计/免责套话: {m.group(0)}")
        # Only conclusion/discussion may briefly mention limitations
        in_limit_section = any(tok in current_section for tok in ("结论", "讨论"))
        if not in_limit_section:
            for m in AUDIT_NON_LIMIT_RE.finditer(raw):
                errors.append(f"第{lineno}行 非结论章节含防御表达: {m.group(0)}")
        for m in REVIEW_CLICHE_RE.finditer(raw):
            errors.append(f"第{lineno}行 含禁止的贬低/夸大套话: {m.group(0)}")
        for m in SCAFFOLD_META_RE.finditer(raw):
            errors.append(f"第{lineno}行 含过于直白的元话语或讲课式口语过渡: {m.group(0)}")
        if route == "qualitative":
            for m in QUAL_PROPOSITION_LIST_RE.finditer(raw):
                errors.append(f"第{lineno}行 定性论文禁止定量式命题/假设编号写法: {m.group(0)}")
        for m in AUTHOR_LED_ZH_RE.finditer(raw):
            errors.append(f"第{lineno}行 禁止中文作者开头: {m.group(0).strip()}")
        for m in AUTHOR_LED_EN_RE.finditer(raw):
            errors.append(f"第{lineno}行 禁止英文作者开头: {m.group(0).strip()}")
        for m in STUDY_LED_RE.finditer(raw):
            errors.append(f"第{lineno}行 禁止研究载体开头: {m.group(0).strip()}")

        if current_section not in {"内容提要", "摘要", "参考文献", "References"}:
            for cm in CITATION_RE.finditer(raw):
                parts = [p.strip() for p in re.split(r"[；;]", cm.group(1)) if p.strip()]
                resolved = [_strip_locator(p) for p in parts]
                if all(k in marker_map for k in resolved):
                    used_markers.update(resolved)
                elif any(re.fullmatch(r".{2,80}[,，]\s*(?:18|19|20)\d{2}[a-z]?(?:[,，:：].*)?", p) for p in parts):
                    errors.append(f"第{lineno}行 引文未在 references 中登记: ({cm.group(1)})")

    if route == "qualitative":
        for bucket_key, paras in analysis_section_buckets.items():
            num_hits = [ln for ln, txt in paras if QUAL_ANALYSIS_ENUM_NUM_RE.search(txt)]
            seq_hits = [ln for ln, txt in paras if QUAL_ANALYSIS_ENUM_SEQ_RE.search(txt)]
            if len(num_hits) >= 2:
                errors.append(
                    f"定性经验分析禁止分点贴标签罗列（{bucket_key} 第{num_hits}行连续出现“第一/第二/第三条/种”段落开头）"
                )
            if len(seq_hits) >= 2:
                errors.append(
                    f"定性经验分析禁止分点平铺罗列（{bucket_key} 第{seq_hits}行连续出现“首先/其次/最后”段落开头）"
                )

    abstract_text = "".join(abstract_lines)
    abstract_chars = len(re.sub(r"\s+", "", abstract_text))
    if abstract_chars < 220 or abstract_chars > 550:
        warnings.append(f"内容提要字数为 {abstract_chars} 字（建议 300–450 字）")

    unused = sorted(set(marker_map) - used_markers)
    if unused:
        errors.append(f"references 中存在正文未引用的条目: {'、'.join(unused)}")

    h2_headings = list(chapter_chars.keys())
    if route == "qualitative" and outline.get("heading_policy") == "qualitative_academic_v1":
        from outline_b import FUNCTION_TITLES, _chapter_modules
        blocks = re.split(r"(?m)^##[ \t]+", markdown_text)[1:]
        blocks = [s for s in blocks if s.split("\n", 1)[0].strip() not in ("摘要", "内容提要")]
        if len(blocks) != len(outline["chapters"]):
            errors.append("正文章节数与学术细纲不一致")
        for ch, block in zip(outline["chapters"], blocks):
            mods = _chapter_modules(ch)
            if len(mods) != 1 or not mods <= FUNCTION_TITLES.keys():
                continue
            name = FUNCTION_TITLES[next(iter(mods))]
            title = block.split("\n", 1)[0].strip()
            if re.sub(r"^[一二三四五六七八九十]+、\s*", "", title) != name:
                errors.append(f"功能章标题应为{name}")
            if "problem" in mods and re.search(r"(?m)^\s*(?:#{3,6}\s|（[一二三四五六七八九十]+）)", block):
                errors.append("问题提出不设小标题")
    if route == "qualitative" and outline.get("logic_plan"):
        expected = [ch["title"] for ch in outline["chapters"]]
        actual = [re.sub(r"^[一二三四五六七八九十]+、\s*", "", t) for t in h2_headings]
        if actual != expected:
            errors.append("正文章序或标题与逻辑大纲不符")
        blocks = re.split(r"(?m)^##[ \t]+", markdown_text)[1:]
        blocks = [b for b in blocks if b.splitlines() and b.splitlines()[0].strip() not in ("摘要", "内容提要")]
        if len(blocks) >= 3:
            sections = re.findall(r"(?m)^### +(?:（[一二三四五六七八九十]+）)? *(.+?) *$", blocks[2])
            if sections != [item["name"] for item in outline["logic_plan"]["dimensions"]]:
                errors.append("正文分析框架各节与大纲维度不符")
        if FORMAL_RANGE[0] <= outline.get("target_words", 0) <= FORMAL_RANGE[1] and not FORMAL_RANGE[0] <= body_chars <= FORMAL_RANGE[1]:
            errors.append("正式正文应为16000至20000有效字符")
    expected_chapters = len(outline.get("chapters", []))
    if expected_chapters and len(h2_headings) != expected_chapters:
        warnings.append(f"正文章节数({len(h2_headings)})与细纲章节数({expected_chapters})不同")

    distribution, module_pct = _length_report(outline, chapter_chars, body_chars, warnings)

    return {
        "status": "passed" if not errors else "needs_revision",
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "abstract_chars": abstract_chars,
            "body_chars": body_chars,
            "chapters": len(h2_headings),
            "references_total": len(references),
            "references_cited": len(used_markers),
        },
        "distribution": distribution,
        "module_pct": module_pct,
        "headings": h2_headings,
    }


def save_draft(work_dir: str | Path, markdown_text: str, references: list[dict]) -> dict:
    """Save manuscript + references and run deterministic checks."""
    work = Path(work_dir).resolve()
    md_path = work / "manuscript.md"
    md_path.write_text(markdown_text.rstrip() + "\n", encoding="utf-8")
    ref_path = write_json(work / "references.json", references)
    report = check_manuscript(work, markdown_text, references)
    report["manuscript_path"] = str(md_path)
    report["manuscript_sha256"] = sha256_file(md_path)
    report["references_path"] = str(ref_path)
    report["references_sha256"] = sha256_file(ref_path)
    write_json(work / "draft_check.json", report)
    return report
