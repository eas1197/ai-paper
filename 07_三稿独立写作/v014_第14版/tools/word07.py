"""Render a V14 manuscript using a deterministic Word layout."""
from pathlib import Path
import re


PROFILES = {
    "china_social_sciences": {"size": 12, "line": 20, "width": 432, "height": 700, "footnotes": True},
    "author_date": {"size": 11, "line": 17, "width": 450, "height": 700, "footnotes": False},
}
DEFAULT_PROFILE = "china_social_sciences"
CITATION = re.compile(r"[（(]([^（）()]+)[）)]([。；，、！？.!?]?)")
NUMERALS = "一二三四五六七八九十"


def export_word(markdown, destination, profile=DEFAULT_PROFILE, references=()):
    """Use the source's exact references. Unresolved citations stop footnote export."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.opc.packuri import PackURI
    from docx.opc.part import XmlPart
    from docx.oxml import OxmlElement, parse_xml
    from docx.oxml.ns import nsdecls, qn
    from docx.shared import Cm, Pt, RGBColor

    def xml(parent, tag, **attributes):
        node = OxmlElement("w:" + tag)
        for key, value in attributes.items():
            node.set(qn("w:" + key), str(value))
        parent.append(node)
        return node

    if profile not in PROFILES:
        raise ValueError(f"未知 Word 模板 {profile}")
    layout = PROFILES[profile]
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Pt((sec.page_width.pt - layout["width"]) / 2)
    sec.top_margin = sec.bottom_margin = Pt((sec.page_height.pt - layout["height"]) / 2)
    grid = sec._sectPr.find(qn("w:docGrid"))
    grid.set(qn("w:type"), "linesAndChars" if layout["footnotes"] else "default")
    grid.set(qn("w:linePitch"), str(layout["line"] * 20))
    for name, size in (("Normal", layout["size"]), ("Title", 18), ("Heading 1", 14),
                       ("Heading 2", 12), ("Heading 3", 12), ("Caption", 10.5)):
        style = doc.styles[name]
        style.font.name, style.font.size = "Times New Roman", Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
        fmt = style.paragraph_format
        fmt.line_spacing = Pt(layout["line"])
        fmt.space_before = fmt.space_after = Pt(0)
        fmt.keep_with_next = name != "Normal"
        fmt.widow_control = True
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    xml(footer._p, "fldSimple", instr="PAGE")

    notes = None
    entries = {row["marker"].strip(" （）()"): row["entry"] for row in references}
    if layout["footnotes"]:
        settings = doc.settings.element
        fpr = settings.find(qn("w:footnotePr"))
        if fpr is None:
            fpr = xml(settings, "footnotePr")
        fpr.insert(0, OxmlElement("w:numFmt"))
        fpr[0].set(qn("w:val"), "decimalEnclosedCircle")
        fpr.insert(1, OxmlElement("w:numRestart"))
        fpr[1].set(qn("w:val"), "eachPage")
        notes = parse_xml("<w:footnotes " + nsdecls("w") + "/>")
        part = XmlPart(PackURI("/word/footnotes.xml"),
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml",
                       notes, doc.part.package)
        doc.part.relate_to(part, RELATIONSHIP_TYPE.FOOTNOTES)
        for ident, kind in ((-1, "separator"), (0, "continuationSeparator")):
            xml(xml(xml(xml(notes, "footnote", id=ident, type=kind), "p"), "r"), kind)

    def add_note(paragraph, keys):
        ident = len(notes) - 1
        anchor = paragraph.add_run()
        anchor.font.superscript = True
        anchor.font.size = Pt(9)
        anchor._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")
        xml(anchor._r, "footnoteReference", id=ident)
        p = xml(xml(notes, "footnote", id=ident), "p")
        xml(xml(p, "pPr"), "snapToGrid", val=0)
        for text in (None, " " + "；".join(entries[k].rstrip("。") for k in keys) + "。"):
            r = xml(p, "r")
            pr = xml(r, "rPr")
            xml(pr, "rFonts", eastAsia="仿宋", ascii="Times New Roman", hAnsi="Times New Roman")
            xml(pr, "sz", val=21)
            if text is None:
                xml(pr, "vertAlign", val="superscript")
                xml(r, "footnoteRef")
            else:
                t = xml(r, "t")
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                t.text = text

    def add_text(paragraph, text, citing=True):
        cursor = 0
        if notes is not None and citing:
            for match in CITATION.finditer(text):
                groups = [item.strip() for item in re.split(r"[；;]", match[1])]
                if all(key in entries for key in groups):
                    paragraph.add_run(text[cursor:match.start()] + match[2])
                    add_note(paragraph, groups)
                    cursor = match.end()
                elif any(re.fullmatch(r".{2,90}[,，]\s*(?:18|19|20)\d{2}[a-z]?", key) for key in groups):
                    raise ValueError(f"无法对应页下注的引证 {match[1]}")
        for index, fragment in enumerate(re.split(r"\*\*(.*?)\*\*", text[cursor:])):
            if fragment:
                paragraph.add_run(fragment).bold = bool(index % 2)

    bibliography = False
    counters = [0, 0]
    lines = Path(markdown).read_text(encoding="utf-8-sig").splitlines()
    table_until = 0
    for index, raw in enumerate(lines):
        if index < table_until:
            continue
        line = raw.strip()
        if not line:
            continue
        if (not bibliography and line.startswith("|") and index + 1 < len(lines)
                and re.fullmatch(r"\s*\|?[ |:\-]+\|?\s*", lines[index + 1])
                and "---" in lines[index + 1]):
            rows = [line.strip("|").split("|")]
            table_until = index + 2
            while table_until < len(lines) and lines[table_until].strip().startswith("|"):
                rows.append(lines[table_until].strip().strip("|").split("|"))
                table_until += 1
            if any(len(row) != len(rows[0]) for row in rows):
                raise ValueError("Markdown 表格各行列数不一致")
            table = doc.add_table(rows=0, cols=len(rows[0]), style="Table Grid")
            for row_index, values in enumerate(rows):
                row = table.add_row()
                if row_index == 0:
                    xml(row._tr.get_or_add_trPr(), "tblHeader")
                for cell, value in zip(row.cells, values):
                    add_text(cell.paragraphs[0], value.strip())
            continue
        heading = re.fullmatch(r"(#{1,4}) (.+)", line)
        if heading:
            level, title = len(heading[1]), heading[2]
            bibliography = level == 2 and title in {"参考文献", "References", "Bibliography"}
            if bibliography and notes is not None:
                continue
            if notes is not None and level >= 2 and not bibliography:
                if title == "摘要":
                    title = "内容提要"
                elif level == 2 and re.match(r"^[\d一二三四五六七八九十]+、", title):
                    counters[0] += 1
                    counters[1] = 0
                    number = NUMERALS[counters[0] - 1] if counters[0] <= len(NUMERALS) else str(counters[0])
                    title = number + "、" + title.split("、", 1)[1]
                elif level == 3:
                    counters[1] += 1
                    number = NUMERALS[counters[1] - 1] if counters[1] <= len(NUMERALS) else str(counters[1])
                    title = "（" + number + "）" + title
            p = doc.add_paragraph(title, "Title" if level == 1 else f"Heading {level - 1}")
            if level == 1:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                doc.core_properties.title = title
        elif not bibliography or notes is None:
            caption = bool(re.match(r"^[图表]\s*\d+\s*[：: .、]", line))
            p = doc.add_paragraph(style="Caption" if caption else "Normal")
            if not caption and not bibliography and not line.startswith("**关键词"):
                p.paragraph_format.first_line_indent = Pt(layout["size"] * 2)
            add_text(p, line, citing=not bibliography)
    destination = Path(destination)
    doc.save(destination)
    return destination
