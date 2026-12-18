"""Render a V14 manuscript using a deterministic Word layout."""
from pathlib import Path
import re


PROFILES = {
    "china_social_sciences": {"size": 12, "line": 20, "width": 432, "height": 700, "footnotes": True},
    "author_date": {"size": 11, "line": 17, "width": 450, "height": 700, "footnotes": False},
}
DEFAULT_PROFILE = "china_social_sciences"
CITATION = re.compile(r"[（(]([^（）()]+)[）)]([。；，、！？.!?]?)")
CITATION_LOCATOR = re.compile(
    r"^(?P<base>.+?)\s*(?:[,，:：]\s*(?P<zh>第\s*\d+(?:[—–\-]\d+)?\s*页)|[,，]\s*(?P<en>p{1,2}\.\s*\d+(?:[—–\-]\d+)?)|[:：]\s*(?P<num>\d+(?:[—–\-]\d+)?))$",
    re.I,
)
NUMERALS = "一二三四五六七八九十"


def _resolve_citation_key(key, entries):
    if key in entries:
        return key, ""
    matched = CITATION_LOCATOR.fullmatch(key)
    if matched:
        base = matched.group("base").strip()
        if base in entries:
            if matched.group("zh"):
                return base, matched.group("zh").replace(" ", "")
            if matched.group("en"):
                return base, matched.group("en").strip()
            return base, f"第{matched.group('num')}页"
    return None


def reference_text(row, repeated):
    """Render known note shapes while retaining the reviewed bibliographic information."""
    entry = row["entry"].strip()
    if repeated and row.get("repeat_entry"):
        return row["repeat_entry"].strip()
    chinese_article = re.fullmatch(
        r"([^，]+)，(\d{4})[a-z]?，(《[^》]+》)，(《[^》]+》)(第\d+期)(.*)", entry)
    if chinese_article:
        author, year, title, journal, issue, locator = chinese_article.groups()
        return f"{author}：{title}，{journal}{year}年{issue}{locator}"
    legacy_english = re.fullmatch(
        r'(.+?)\. (\d{4})\. "([^"]+)" (.+?) (\d+)\((\d+)\):\s*([0-9–—-]+)\.?', entry)
    if legacy_english:
        author, year, title, journal, volume, issue, pages = legacy_english.groups()
        title = title.rstrip(".")
        if repeated:
            return f'{author}, “{title},” pp.{pages}.'
        return f'{author}, “{title},” *{journal}*, vol. {volume}, no. {issue} ({year}), pp.{pages}.'
    book = re.fullmatch(
        r"([^：《]+：《[^》]+》)，[^：，]+：[^，]+，\s*\d{4}\s*年(?:版)?，(第[^。]+页)[。.]?", entry)
    if book and repeated:
        return f"{book[1]}，{book[2]}。"
    english_article = re.fullmatch(
        r'([^“]+)(“[^”]+”)\s*,?\s*([^,*]+),\s*((?:vol\.|no\.).*?)(,\s*pp?\..+)?', entry)
    if english_article:
        author, title, journal, issue, pages = english_article.groups()
        if repeated and pages:
            return f"{author.rstrip()} {title}{pages}"
        return f"{author.rstrip()} {title} *{journal.strip()}*, {issue}{pages or ''}"
    return entry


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
    if layout["footnotes"]:
        grid.set(qn("w:charSpace"), "0")
    for name, size in (("Normal", layout["size"]), ("Title", 18), ("Heading 1", 14),
                       ("Heading 2", 12), ("Heading 3", 12), ("Caption", 10.5)):
        style = doc.styles[name]
        style.font.name, style.font.size = "Times New Roman", Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        fonts = style.element.get_or_add_rPr().rFonts
        for attribute in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn(f"w:{attribute}"), None)
        fonts.set(qn("w:eastAsia"), "黑体" if layout["footnotes"] and name in
                  {"Title", "Heading 1", "Heading 2", "Heading 3"} else "宋体")
        style.font.bold = name == "Title" or name.startswith("Heading")
        style.font.italic = False
        if name == "Title" and layout["footnotes"]:
            for border in style.element.xpath("./w:pPr/w:pBdr"):
                border.getparent().remove(border)
        fmt = style.paragraph_format
        fmt.line_spacing = Pt(layout["line"])
        fmt.space_before = fmt.space_after = Pt(0)
        fmt.keep_with_next = name != "Normal"
        fmt.widow_control = True
    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.paragraph_format.line_spacing = Pt(12)
    field = xml(footer._p, "fldSimple", instr="PAGE")
    xml(xml(field, "r"), "t").text = "1"

    notes = None
    entries = {row["marker"].strip(" （）()"): row for row in references}
    seen = set()
    if layout["footnotes"]:
        settings = doc.settings.element
        fpr = settings.find(qn("w:footnotePr"))
        if fpr is None:
            fpr = OxmlElement("w:footnotePr")
            settings.insert_element_before(fpr, "w:endnotePr", "w:compat", "w:docVars", "w:rsids")
        section_fpr = OxmlElement("w:footnotePr")
        sec._sectPr.insert_element_before(section_fpr, "w:endnotePr", "w:type", "w:pgSz")
        for parent in (fpr, section_fpr):
            xml(parent, "numFmt", val="decimalEnclosedCircle")
            xml(parent, "numRestart", val="eachPage")
        for ident in (-1, 0):
            xml(fpr, "footnote", id=ident)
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
        def footnote_run(text=None, italic=False):
            r = xml(p, "r")
            pr = xml(r, "rPr")
            xml(pr, "rFonts", eastAsia="仿宋", ascii="Times New Roman", hAnsi="Times New Roman")
            if italic:
                xml(pr, "i")
            xml(pr, "sz", val=21)
            if text is None:
                xml(pr, "vertAlign", val="superscript")
                xml(r, "footnoteRef")
            else:
                t = xml(r, "t")
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
                t.text = text

        footnote_run()
        footnote_run(" ")
        for index, item in enumerate(keys):
            key, locator = item if isinstance(item, tuple) else (item, "")
            if index:
                footnote_run("；")
            row = entries[key]
            entry = reference_text(row, key in seen)
            seen.add(key)
            if locator and locator not in entry:
                entry = entry.rstrip("。.")
                sep = "，" if re.search(r"[\u3400-\u9fff]", entry) else ", "
                entry = f"{entry}{sep}{locator}"
            if index < len(keys) - 1:
                entry = entry.rstrip("。.")
            elif not entry.endswith(("。", ".", "！", "？")):
                entry += "。" if re.search(r"[\u3400-\u9fff]", entry) else "."
            for number, chunk in enumerate(re.split(r"(?<!\*)\*([^*]+)\*(?!\*)", entry)):
                if chunk:
                    footnote_run(chunk, italic=bool(number % 2))

    def add_inline(paragraph, text):
        for index, fragment in enumerate(re.split(r"\*\*(.*?)\*\*", text)):
            if fragment:
                paragraph.add_run(fragment).bold = bool(index % 2)

    def add_text(paragraph, text, citing=True):
        cursor = 0
        if notes is not None and citing:
            for match in CITATION.finditer(text):
                groups = [item.strip() for item in re.split(r"[；;]", match[1])]
                resolved = [_resolve_citation_key(key, entries) for key in groups]
                if all(item is not None for item in resolved):
                    add_inline(paragraph, text[cursor:match.start()] + match[2])
                    add_note(paragraph, resolved)
                    cursor = match.end()
                elif any(re.fullmatch(r".{2,90}[,，]\s*(?:18|19|20)\d{2}[a-z]?", key) for key in groups):
                    raise ValueError(f"无法对应页下注的引证 {match[1]}")
        add_inline(paragraph, text[cursor:])

    bibliography = False
    counters = [0, 0, 0]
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
            if notes is not None:
                borders = xml(table._tbl.tblPr, "tblBorders")
                for side in ("top", "bottom", "left", "right", "insideH", "insideV"):
                    xml(borders, side, val="single" if side in {"top", "bottom"} else "nil", sz=4)
            for row_index, values in enumerate(rows):
                row = table.add_row()
                if notes is not None:
                    xml(row._tr.get_or_add_trPr(), "cantSplit")
                if row_index == 0:
                    xml(row._tr.get_or_add_trPr(), "tblHeader")
                for cell, value in zip(row.cells, values):
                    p = cell.paragraphs[0]
                    p.paragraph_format.keep_with_next = row_index == 0
                    if notes is not None:
                        p.paragraph_format.line_spacing = Pt(16)
                        if row_index == 0:
                            borders = xml(cell._tc.get_or_add_tcPr(), "tcBorders")
                            xml(borders, "bottom", val="single", sz=4)
                        elif re.fullmatch(r"[-+−]?[0-9][0-9,.]*%?", value.strip()):
                            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    add_text(p, value.strip())
            continue
        image = re.fullmatch(r"!\[([^]]*)\]\(([^)]+)\)", line)
        if notes is not None and not bibliography and image:
            root = Path(markdown).resolve().parent
            source = (root / image[2]).resolve()
            if not source.is_relative_to(root) or not source.is_file():
                raise ValueError(f"图像须为稿件目录内可用的本地图像 {image[2]}")
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.keep_with_next = index + 1 < len(lines) and lines[index + 1].strip().startswith("图")
            picture = p.add_run().add_picture(str(source))
            if picture.width > Pt(layout["width"]):
                picture.height = int(picture.height * Pt(layout["width"]) / picture.width)
                picture.width = Pt(layout["width"])
            picture._inline.docPr.set("descr", image[1])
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
                elif level == 2 and title not in {"内容提要", "关键词", "Abstract", "Keywords",
                                                    "附录", "致谢", "英文题名", "英文摘要", "英文关键词", "English Title"} and not title.startswith("附录"):
                    counters[0] += 1
                    counters[1:] = [0, 0]
                    number = NUMERALS[counters[0] - 1] if counters[0] <= len(NUMERALS) else str(counters[0])
                    title = number + "、" + re.sub(r"^[\d一二三四五六七八九十]+[、.．]\s*", "", title)
                elif level == 3:
                    counters[1] += 1
                    number = NUMERALS[counters[1] - 1] if counters[1] <= len(NUMERALS) else str(counters[1])
                    counters[2] = 0
                    title = "（" + number + "）" + re.sub(r"^[（(][\d一二三四五六七八九十]+[）)]\s*", "", title)
                elif level == 4:
                    counters[2] += 1
                    title = f"{counters[2]}. " + re.sub(r"^\d+[、.．]\s*", "", title)
            p = doc.add_paragraph(title, "Title" if level == 1 else f"Heading {level - 1}")
            if level == 1:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                doc.core_properties.title = title
        elif not bibliography or notes is None:
            caption = bool(re.match(r"^[图表]\s*\d+\s*[：: .、]", line))
            p = doc.add_paragraph(style="Caption" if caption else "Normal")
            metadata = re.match(r"^(?:\*\*)?(?:关键词|关键词语|Keywords|Key words)[：:　\s*]", line, re.I)
            if not caption and not bibliography and not metadata:
                p.paragraph_format.first_line_indent = Pt(layout["size"] * 2)
            if caption:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.keep_with_next = line.startswith("表")
            add_text(p, line, citing=not bibliography)
    destination = Path(destination)
    doc.save(destination)
    return destination
