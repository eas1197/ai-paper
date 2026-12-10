"""Stage 2 of writing_b (b.2): draft from outline + language_library + deterministic checks.

No LLM text-review stage. Deterministic checks enforce:
- Citation and reference consistency against frozen source ledger
- No leaked internal IDs
- No defensive/audit phrasing
- No author-led or study-led opening sentences
- No review cliches ("现有研究都忽略了", "本文填补了空白")
- In qualitative route: no quantitative-style numbered proposition lists ("命题1/命题2/假设1/H1")
- Chapter word distribution report
"""
from __future__ import annotations

import re
from pathlib import Path

from ingest import LANGUAGE_LIB, load_json, sha256_file, write_json

INTERNAL_ID_RE = re.compile(
    r"\b(?:A_[0-9a-f]{12,}|T_[0-9a-f]{12,}|M\d{2,3}|D[1-9]\b|E0?\d\b|MAT_\d{3})\b"
)
AUDIT_GLOBAL_RE = re.compile(
    r"仍未知|依然未知|均未知|未知[。；，,]|据称|(?<!之)所称(?!赞)|据[^，。；\n]{1,12}转述"
    r"|未能确认|无法判断|尚不能证明|无法归于|仍未核实|尚未核实|值得进一步核查"
)
AUDIT_NON_LIMIT_RE = re.compile(r"未明[。；，]|尚不清楚|仍未确定|仍缺[^，。；\n]{0,12}记录")
REVIEW_CLICHE_RE = re.compile(
    r"现有研究都忽略了|已有研究都忽略了|学界普遍忽略了|本文填补了[^，。；\n]{0,12}空白"
    r"|填补了国内[^，。；\n]{0,12}空白|填补了该领域[^，。；\n]{0,12}空白|错误地认为|错误地使用了"
)
QUAL_PROPOSITION_LIST_RE = re.compile(r"命题\s*[1-9一二三四五六七八九十]|假设\s*[1-9一二三四五六七八九十]|\bH[1-9]\b")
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


def build_draft_request(work_dir: str | Path) -> dict:
    """Build a clean, concise full-manuscript drafting request from outline + language_library."""
    work = Path(work_dir).resolve()
    brief = load_json(work / "clean_brief.json")
    outline = load_json(work / "outline.json")
    lang = load_language_library()

    instruction = (
        "请严格按照 outline（已审定细纲 b.2）、clean_brief（已冻结的文献与一手案例材料）和 language_library（语言库）撰写完整学术论文。\n"
        "格式要求（适配《中国社会科学》排版）：\n"
        "1. 第一行使用 `# 论文标题`。\n"
        "2. 第二部分使用 `## 内容提要`，撰写 300—450 字提要，概括研究问题、方法与案例、核心发现及理论意义，提要内不加括号引注。\n"
        "3. 紧随其后一行写 `**关键词**：词1；词2；词3；词4`。\n"
        "4. 正文一级标题使用 `## 一、...`，二级标题使用 `### （一）...`，三级标题使用 `#### 1. ...`。\n"
        "5. 严格遵守细纲的分节与篇幅分布：文献综述按 2–3 个分组小节充分展开组内各种逻辑关系；定性理论框架紧跟核心概念自然推演，禁止写成“命题1、命题2”清单。\n"
        "6. 文中引用文献或材料时，用括号括注对应 marker（如`（陈鹏，2016）`），多条用中文分号分隔；同时提供结构化 references 数组。\n"
        "7. 严格遵守语言库：自然可读、言辞平和、零比喻拟人、零防御/审计套话、零作者/研究载体开头、不编造引文与原话。\n"
        "输出 JSON 对象：包含 manuscript（完整 Markdown 正文，末尾不重复写参考文献清单）和 references（数组）。"
    )
    request = {
        "stage": "writing_b2_draft",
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
    abstract_lines: list[str] = []
    chapter_chars: dict[str, int] = {}
    body_chars = 0
    used_markers: set[str] = set()

    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if stripped.startswith("## "):
            current_section = stripped[3:].strip()
            if current_section not in {"内容提要", "摘要", "关键词", "参考文献", "References"}:
                chapter_chars.setdefault(current_section, 0)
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

        for m in INTERNAL_ID_RE.finditer(raw):
            errors.append(f"第{lineno}行 泄露内部编号: {m.group(0)}")
        for m in AUDIT_GLOBAL_RE.finditer(raw):
            errors.append(f"第{lineno}行 含禁止的防御/审计套话: {m.group(0)}")
        in_limit_section = any(tok in current_section for tok in ("方法", "研究设计", "案例", "结论", "讨论"))
        if not in_limit_section:
            for m in AUDIT_NON_LIMIT_RE.finditer(raw):
                errors.append(f"第{lineno}行 非局限章节含防御表达: {m.group(0)}")
        for m in REVIEW_CLICHE_RE.finditer(raw):
            errors.append(f"第{lineno}行 含禁止的贬低/夸大套话: {m.group(0)}")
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

    abstract_text = "".join(abstract_lines)
    abstract_chars = len(re.sub(r"\s+", "", abstract_text))
    if abstract_chars < 220 or abstract_chars > 550:
        warnings.append(f"内容提要字数为 {abstract_chars} 字（建议 300–450 字）")

    unused = sorted(set(marker_map) - used_markers)
    if unused:
        errors.append(f"references 中存在正文未引用的条目: {'、'.join(unused)}")

    h2_headings = list(chapter_chars.keys())
    expected_chapters = len(outline.get("chapters", []))
    if expected_chapters and len(h2_headings) != expected_chapters:
        warnings.append(f"正文章节数({len(h2_headings)})与细纲章节数({expected_chapters})不同")

    distribution = [
        {
            "chapter": title,
            "chars": cnt,
            "ratio_pct": round(cnt / body_chars * 100, 1) if body_chars else 0.0,
        }
        for title, cnt in chapter_chars.items()
    ]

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
