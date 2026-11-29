from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import writing_plan
import run_mode


def chapter(identifier):
    return {
        "id": identifier, "title": identifier, "task": "State one inference",
        "bridge": "Connect its scope to the next comparison",
        "sections": [{"title": "Evidence and inference", "task": "Compare two claims",
                      "argument": "Specify where the claims diverge",
                      "evidence_use": "Contrast the recorded material with the proposition",
                      "source_ids": ["T", "E"]}],
    }


def packet(dimension_count):
    dimensions = [{"id": f"d{i}", "title": f"维度 {i}", "deduction": "Deduction for this fixture"}
                  for i in range(dimension_count)]
    return {
        "method": "secondary_interviews", "core_question": "Fixture question?",
        "answer_strategy": "Integrate comparative evidence",
        "sources": {"T": {"kind": "theory", "label": "Theory fixture", "locator": "test index T"},
                    "E": {"kind": "empirical", "label": "Evidence fixture", "locator": "test index E"}},
        "framework": {**dict.fromkeys(writing_plan.FRAMEWORK_FIELDS, "Framework detail"),
                      "dimensions": dimensions},
        "case": dict.fromkeys(writing_plan.CASE_FIELDS, "Case detail"),
        "chapters": [chapter(key) for key in ("problem", "framework", "case",
                                             *(item["id"] for item in dimensions), "conclusion")],
    }


class WritingPlanTest(unittest.TestCase):
    def test_dimension_count_follows_framework_and_sections_have_tasks(self):
        for count in (2, 4):
            report = writing_plan.render(packet(count))
            self.assertEqual(report.count("### 维度 "), count)
            self.assertIn("材料与用途", report)
        invalid = packet(2)
        invalid["chapters"][3]["sections"][0]["source_ids"] = ["T"]
        with self.assertRaisesRegex(ValueError, "empirical material"):
            writing_plan.render(invalid)
        with self.assertRaisesRegex(ValueError, "match the framework"):
            writing_plan.render(dict(invalid, chapters=invalid["chapters"][:-1]))

    def test_progressive_plan_groups_dimensions_and_rejects_a_broken_theory_transition(self):
        data = packet(2)
        for chapter_task in data["chapters"]:
            chapter_task.update(question="What happens?", prior_understanding="Prior result",
                                argument="Compare mechanisms", evidence_use="Use the material")
            for section in chapter_task["sections"]:
                section.update(question="How?", prior_understanding="Earlier result", bridge="Next comparison")
        data["chapters"][1]["dimension_ids"] = ["d0", "d1"]
        data["chapters"] = [data["chapters"][0], data["chapters"][1], data["chapters"][-1]]
        data["sources"]["A"] = {"kind": "literature", "label": "Fixture study", "locator": "abstract"}
        data.update(plan_contract="progressive",
                    core_readings={"A": dict.fromkeys(writing_plan.READING_FIELDS, "Reading detail")},
                    review_paths=[
                        {"question": "How?", "explanation": "First approach", "open_question": "When?",
                         "source_ids": ["A"]},
                        {"question": "When?", "explanation": "Second approach", "open_question": "For whom?",
                         "source_ids": ["A"]}],
                    review_synthesis="Compare scope conditions and derive the dimensions")
        self.assertIn("统一评述", writing_plan.render(data))
        data["review_paths"][1]["question"] = "Unconnected question"
        with self.assertRaisesRegex(ValueError, "preceding open question"):
            writing_plan.render(data)

    def test_default_plan_and_explicit_full_policy(self):
        with tempfile.TemporaryDirectory(dir=run_mode.ROOT) as folder:
            with patch.object(run_mode, "RUNS", Path(folder)):
                for full, method, expected in ((False, "secondary_interviews", "plan"),
                                                (True, "quantitative", "full")):
                    work = run_mode.start(f"fixture_{expected}", "Test", full_paper=full)
                    manifest = run_mode.verified_run(work)
                    plan = writing_plan.produce(work, dict(packet(1), method=method), manifest)
                    review = run_mode.load(work / "writing/writing_plan_review_request.json")
                    self.assertTrue(plan.exists())
                    self.assertEqual(review["requested_deliverable"], expected)
                    self.assertEqual(review["review_status"], "pending")
                    self.assertFalse(review["formal_eligible"])
                    self.assertEqual(len(review["substantive_review_questions"]), 8)
                    self.assertTrue(any("调换两个章节的顺序" in q for q in review["substantive_review_questions"]))
