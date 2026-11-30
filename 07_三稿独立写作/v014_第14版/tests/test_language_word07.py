from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from test_stage07 import stage07
from word07 import export_word


class LanguageResourcesTest(unittest.TestCase):
    def test_examples_distinguish_register_and_preserve_causal_scope(self):
        templates = Path(stage07.__file__).resolve().parents[1] / "templates"
        for name in ("文字要求.md", "定量社会学论文逐段写作与语言规则.md"):
            text = (templates / name).read_text(encoding="utf-8-sig")
            self.assertIn("过度学术化 | 过度口语化 | 合格学术表达", text)
            self.assertIn("每个家庭条件不一样，做法也不一样", text)
            self.assertIn("不同资源条件下的家庭采取了不同策略", text)
            self.assertIn("不要求固定的段式或总结句", text)


class WordExportTest(unittest.TestCase):
    def test_profiles_and_unresolved_citation(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "manuscript.md"
            source.write_text("# 研究\n\n## 摘要\n\n## 1、经验发现\n\n"
                              "### 资金\n\n业主查看账目（材料，2026）。\n\n"
                              "## 参考文献\n\n材料：公开报告。\n", encoding="utf-8")
            refs = [{"marker": "材料，2026", "entry": "材料：公开报告。"}]
            default = export_word(source, folder / "default.docx", references=refs)
            with ZipFile(default) as package:
                document = package.read("word/document.xml").decode()
                self.assertIn("一、经验发现", document)
                self.assertIn("（一）资金", document)
                self.assertIn("。", document)
                self.assertRegex(document, r'<w:r><w:rPr>[^<]*(?:<[^>]+>)*?'
                                 r'<w:vertAlign w:val="superscript"/>'
                                 r'</w:rPr><w:footnoteReference w:id="1"/></w:r>')
                self.assertIn('w:sz w:val="18"', document)
                self.assertIn('w:val="decimalEnclosedCircle"', package.read("word/settings.xml").decode())
                self.assertNotIn("材料，2026", document)
                self.assertIn("eachPage", package.read("word/settings.xml").decode())
                self.assertIn("公开报告", package.read("word/footnotes.xml").decode())
            other = export_word(source, folder / "other.docx", "author_date")
            with ZipFile(other) as package:
                self.assertNotIn("word/footnotes.xml", package.namelist())
                self.assertIn("材料，2026", package.read("word/document.xml").decode())
            with self.assertRaisesRegex(ValueError, "无法对应"):
                export_word(source, folder / "incomplete.docx")
