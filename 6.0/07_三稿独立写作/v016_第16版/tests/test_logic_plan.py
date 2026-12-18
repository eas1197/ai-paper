"""Offline coverage for qualitative outlines that require a logic plan."""
from copy import deepcopy
import tempfile
import unittest
from pathlib import Path

from test_writing_b import _make_fake_upstream, _sample_outline_v3
from ingest import ingest_candidate_run, load_json
from outline_b import FUNCTION_TITLES, LOGIC_MODE, build_outline_request, save_outline


def make_outline(question, dimension_count):
    outline = _sample_outline_v3()
    chapters = outline["chapters"]
    combined = chapters[1]
    chapters[1:2] = [
        dict(combined, module="literature", target_words=2400, sections=combined["sections"][:2]),
        dict(combined, module="framework", target_words=1800, sections=[]),
    ]
    if dimension_count == 2:
        chapters.pop(-2)
        outline["framework_layers"].pop()
    dimensions = []
    for index, layer in enumerate(outline["framework_layers"], 5):
        dimensions.append(dict(name=layer["layer"], explanation=layer["derivation"], chapter=index))
        chapters[2]["sections"].append(dict(title=layer["layer"], paragraphs=[layer["derivation"]]))
        chapters[index - 1]["transition"] = "解释异议如何触发主张，再比较主张落在谁身上。"
    outline["logic_plan"] = dict(
        question=question,
        perspectives=["互惠规范解释照护期待", "家庭协商解释照护分工的变化"],
        review="已有解释说明家庭如何理解回报，以及成员如何商定分工。",
        gap="子女提出异议之后，既往投入何时才进入讨论，仍待解释。",
        response="比较发生异议前后的分工讨论，考察谁提出投入以及其他成员怎样回应。",
        dimensions=dimensions,
        answer="照护协商遇阻时，家庭成员可以通过援引既往投入重新主张照护义务。",
    )
    for chapter in chapters:
        chapter["title"] = FUNCTION_TITLES.get(chapter["module"], chapter["title"])
        for section in chapter["sections"]:
            development = section.pop("paragraphs")[0]
            section["composition_note"] = development
            section["argument_units"] = [
                dict(purpose=chapter["goal"], development=development, sources=[])
            ]
    return outline


class LogicPlanTest(unittest.TestCase):
    def test_request_and_save_variable_dimensions(self):
        for count in (2, 3):
            with self.subTest(count=count), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "writing"
                ingest_candidate_run(_make_fake_upstream(Path(tmp)), work)
                request = build_outline_request(work, target_words=18000)
                self.assertEqual(request["outline_mode"], LOGIC_MODE)
                self.assertIn("16,000–20,000", request["instruction"])
                self.assertIn("共同评述", request["instruction"])
                outline = make_outline(request["clean_brief"]["research_question"], count)
                result = save_outline(work, outline)
                self.assertEqual(result["errors"], [])
                self.assertEqual(load_json(Path(result["logic_plan_json"])), outline["logic_plan"])
                self.assertNotIn("#### 1.1", Path(result["outline_md"]).read_text(encoding="utf-8"))

    def test_rejects_missing_plan_and_inconsistent_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "writing"
            ingest_candidate_run(_make_fake_upstream(Path(tmp)), work)
            request = build_outline_request(work)
            outline = make_outline(request["clean_brief"]["research_question"], 2)
            missing = deepcopy(outline)
            del missing["logic_plan"]
            self.assertEqual(save_outline(work, missing)["status"], "invalid")
            outline["logic_plan"]["question"] = "另一个问题"
            outline["logic_plan"]["dimensions"][1]["chapter"] = 5
            outline["chapters"][2]["sections"].reverse()
            result = save_outline(work, outline)
            self.assertEqual(result["status"], "invalid")
            self.assertTrue(any("冻结研究问题" in error for error in result["errors"]))
            self.assertTrue(any("对应经验第6章" in error for error in result["errors"]))
            self.assertTrue(any("各节标题" in error for error in result["errors"]))
            self.assertFalse((work / "logic_plan.json").exists())
