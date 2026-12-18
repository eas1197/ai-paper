"""Stage 3 of writing_b: strict China Social Sciences Word (.docx) typesetting."""
from __future__ import annotations

import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from ingest import ROOT, load_json, sha256_file, write_json

V14_TOOLS = ROOT / "07_三稿独立写作/v014_第14版/tools"
if str(V14_TOOLS) not in sys.path:
    sys.path.insert(0, str(V14_TOOLS))

from word07 import export_word  # noqa: E402

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def inspect_china_social_sciences_docx(docx_path: Path) -> dict:
    """Inspect generated .docx XML to verify China Social Sciences layout contract."""
    errors: list[str] = []
    with zipfile.ZipFile(docx_path, "r") as zf:
        names = set(zf.namelist())
        doc_xml = ET.fromstring(zf.read("word/document.xml"))
        styles_xml = ET.fromstring(zf.read("word/styles.xml"))
        settings_xml = ET.fromstring(zf.read("word/settings.xml"))
        footnotes_xml = ET.fromstring(zf.read("word/footnotes.xml")) if "word/footnotes.xml" in names else None

    # 1. Footnote numbering (circled numbers restarting each page)
    fpr = settings_xml.find(".//w:footnotePr", NS)
    num_fmt = fpr.find("w:numFmt", NS).attrib.get(f"{{{NS['w']}}}val") if fpr is not None and fpr.find("w:numFmt", NS) is not None else None
    num_restart = fpr.find("w:numRestart", NS).attrib.get(f"{{{NS['w']}}}val") if fpr is not None and fpr.find("w:numRestart", NS) is not None else None
    if num_fmt != "decimalEnclosedCircle":
        errors.append(f"页下注编号格式不符: {num_fmt}（应为 decimalEnclosedCircle）")
    if num_restart != "eachPage":
        errors.append(f"页下注重编号规则不符: {num_restart}（应为 eachPage）")

    # 2. Count footnotes (exclude separator id -1 and continuationSeparator id 0)
    footnote_count = 0
    if footnotes_xml is not None:
        for fn in footnotes_xml.findall("w:footnote", NS):
            fid = int(fn.attrib.get(f"{{{NS['w']}}}id", "0"))
            if fid > 0:
                footnote_count += 1
    if footnote_count == 0:
        errors.append("未生成任何正文页下注")

    # 3. Check styles (Normal=宋体 12pt, Heading 1=黑体 14pt)
    style_summary = {}
    for st in styles_xml.findall("w:style", NS):
        sid = st.attrib.get(f"{{{NS['w']}}}styleId", "")
        if sid in {"Normal", "Title", "Heading1", "Heading2", "Heading3"}:
            rfonts = st.find(".//w:rFonts", NS)
            sz = st.find(".//w:sz", NS)
            style_summary[sid] = {
                "eastAsia": rfonts.attrib.get(f"{{{NS['w']}}}eastAsia") if rfonts is not None else None,
                "half_pt": int(sz.attrib.get(f"{{{NS['w']}}}val")) if sz is not None else None,
            }
    if style_summary.get("Normal", {}).get("eastAsia") != "宋体" or style_summary.get("Normal", {}).get("half_pt") != 24:
        errors.append(f"正文样式不符合宋体小四(12pt): {style_summary.get('Normal')}")
    if style_summary.get("Heading1", {}).get("eastAsia") != "黑体":
        errors.append(f"一级标题样式不符合黑体: {style_summary.get('Heading1')}")

    # 4. Check no stray unresolved author-year citations left in document text
    body_text = "".join(t.text or "" for t in doc_xml.findall(".//w:t", NS))
    stray = re.findall(r"[（(][^（）()]{2,45}[,，]\s*(?:18|19|20)\d{2}[a-z]?[）)]", body_text)
    if stray:
        errors.append(f"正文仍残留未转为页下注的括号引文: {'；'.join(stray[:5])}")

    # 5. Paragraphs & tables count
    paragraphs = doc_xml.findall(".//w:body/w:p", NS)
    tables = doc_xml.findall(".//w:body/w:tbl", NS)

    return {
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "profile": "china_social_sciences",
        "docx_path": str(docx_path),
        "docx_sha256": sha256_file(docx_path),
        "footnote_numbering": {"format": num_fmt, "restart": num_restart},
        "footnote_count": footnote_count,
        "paragraph_count": len(paragraphs),
        "table_count": len(tables),
        "styles": style_summary,
    }


def typeset_work_dir(work_dir: str | Path, *, output_name: str = "manuscript-china_social_sciences.docx") -> dict:
    """Export validated writing_b manuscript to China Social Sciences Word .docx."""
    work = Path(work_dir).resolve()
    check_path = work / "draft_check.json"
    if not check_path.is_file():
        raise FileNotFoundError("Missing draft_check.json; run save_draft first")
    draft_check = load_json(check_path)
    if draft_check.get("status") != "passed":
        raise ValueError(f"正文程序底线检查未通过，禁止排版: {draft_check.get('errors')}")

    from voice_b import export_source
    md_path = export_source(work)
    references = load_json(work / "references.json")
    out_path = work / output_name
    export_word(md_path, out_path, profile="china_social_sciences", references=references)
    report = inspect_china_social_sciences_docx(out_path)
    write_json(work / "typeset_report.json", report)
    if report["status"] != "passed":
        raise ValueError(f"《中国社会科学》版式核验未通过: {report['errors']}")
    return report
