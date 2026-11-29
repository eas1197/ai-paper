from copy import deepcopy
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
        data["chapters"][0].update(functions=["problem", "literature", "framework", "method"], contribution="Set up")
        data["chapters"][1].update(functions=["analysis"], contribution="Compare findings")
        data["chapters"][-1].update(functions=["conclusion"], contribution="Answer")
        data.update(plan_contract="progressive_v2",
                    core_readings={"A": dict.fromkeys(writing_plan.READING_FIELDS, "Reading detail")},
                    review_paths=[
                        {"question": "How?", "explanation": "First approach", "open_question": "When?",
                         "source_ids": ["A"]},
                        {"question": "Under what conditions?", "transition": "Explains the first account’s limit",
                         "explanation": "Second approach", "open_question": "For whom?",
                         "source_ids": ["A"]}],
                    review_synthesis="Compare scope conditions and derive the dimensions")
        for path in data["review_paths"]:
            path["argument_units"] = [{"claim": "Substantive claim", "relation": "Deepens the contrast",
                                       "new_understanding": "Different conditions", "role": "Explains scope",
                                       "source_ids": ["A"]}]
        self.assertIn("统一评述", writing_plan.render(data))
        data["chapters"][0]["functions"].remove("method")
        with self.assertRaisesRegex(ValueError, "six academic functions"):
            writing_plan.render(data)
        data["chapters"][0]["functions"].append("method")
        del data["review_paths"][1]["transition"]
        with self.assertRaisesRegex(ValueError, "previous gap"):
            writing_plan.render(data)

    def test_explanation_paths_allow_competition_and_require_a_role_for_each_source(self):
        sources = {"A": {"kind": "literature"}, "B": {"kind": "literature"}}
        reading = dict.fromkeys(writing_plan.READING_FIELDS, "Recorded fixture detail")
        unit = {"claim": "Discretion changes the process", "relation": "A competing mechanism",
                "new_understanding": "The mechanism depends on supervision",
                "role": "Distinguish discretion from formal requirements", "source_ids": ["A"]}
        first = {"question": "How does allocation occur?", "explanation": "Formal requirements",
                 "open_question": "Does supervision alter implementation?", "source_ids": ["A"],
                 "argument_units": [unit]}
        second = dict(first, question="When does discretion affect implementation?", explanation="Discretion",
                      transition="Different observed conduct can distinguish the competing mechanisms",
                      source_ids=["B"], argument_units=[dict(unit, source_ids=["B"])])
        data = {"plan_contract": "progressive_v2", "core_readings": {"A": reading, "B": reading},
                "review_paths": [first, second], "review_synthesis": "Compare conditions across both explanations"}
        self.assertEqual(writing_plan.progressive_review(data, sources), data["review_synthesis"])
        single = dict(data, core_readings={"A": reading}, review_paths=[first])
        self.assertEqual(writing_plan.progressive_review(single, {"A": sources["A"]}), data["review_synthesis"])
        invalid = deepcopy(data)
        invalid["review_paths"][1]["argument_units"] = []
        with self.assertRaisesRegex(ValueError, "Supply argument units"):
            writing_plan.progressive_review(invalid, sources)
        invalid = deepcopy(data)
        invalid["review_paths"][1]["source_ids"].append("A")
        with self.assertRaisesRegex(ValueError, "needs a role in the argument"):
            writing_plan.progressive_review(invalid, sources)

    def test_precollection_theory_basis_rejects_unsupported_inference(self):
        import importlib.util
        path = writing_plan.ROOT / "06_数据方法与分析/v005_第5版/tools/framework.py"
        spec = importlib.util.spec_from_file_location("research_framework_fixture", path)
        sys.path.insert(0, str(writing_plan.ROOT / "11_文献采集适配/v003_第3版/tools"))
        try:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            sys.path.pop(0)
        note = dict.fromkeys(writing_plan.READING_FIELDS, "Evidence-backed note")
        note["claims"] = [{"claim": "A limited proposition", "kind": "source", "locator": "p. 4",
                           "requires_fulltext": False, "reading": "abstract"}]
        dimension = dict.fromkeys((*module.DIMENSION_FIELDS, "conditions", "intermediate_reasoning",
                                  "observable", "counterevidence"), "Theory-derived detail")
        dimension["theory_source_ids"] = ["A"]
        framework = dict.fromkeys(module.FRAMEWORK_CONTEXT, "Framework detail")
        unit = {"claim": "Claim", "relation": "Qualifies the context", "new_understanding": "Condition",
                "role": "Differentiates explanations", "source_ids": ["A"]}
        framework.update(core_readings={"A": note}, dimensions=[dimension], review_synthesis="Synthesis",
                         review_paths=[{"question": "How?", "explanation": "Account", "open_question": "When?",
                                        "source_ids": ["A"], "argument_units": [unit]}])
        literature = {"rows": [{"article_id": "A"}]}
        module.validate_theory_basis(framework, literature, [], work=Path.cwd())
        claims = note.pop("claims")
        for invalid_claims in (None, [], ["Unsupported assertion"]):
            with self.subTest(claims=invalid_claims):
                if invalid_claims is not None:
                    note["claims"] = invalid_claims
                with self.assertRaisesRegex(ValueError, "evidence-backed claims"):
                    module.validate_theory_basis(framework, literature, [], work=Path.cwd())
        note["claims"] = claims
        dimension["finding"] = "Premature finding"
        with self.assertRaisesRegex(ValueError, "leave findings"):
            module.validate_theory_basis(framework, literature, [], work=Path.cwd())
        del dimension["finding"]
        note["claims"][0]["requires_fulltext"] = True
        with self.assertRaisesRegex(ValueError, "fulltext-dependent"):
            module.validate_theory_basis(framework, literature, [], work=Path.cwd())
        note["claims"][0]["reading"] = "relevant_body"
        with self.assertRaisesRegex(ValueError, "article-bound"):
            module.validate_theory_basis(framework, literature, [], work=Path.cwd())
        with tempfile.TemporaryDirectory(dir=run_mode.ROOT) as folder:
            work = Path(folder)
            snapshot = work / "body.txt"
            snapshot.write_text("A limited proposition from a synthetic section.", encoding="utf-8")
            note["claims"][0]["body_evidence"] = {
                "snapshot": snapshot.name, "sha256": module.sha(snapshot), "article_id": "A",
                "excerpt": "A limited proposition", "locator": "p. 4", "source_url": "https://example.org/article",
            }
            module.validate_theory_basis(framework, literature, [], work=work)
            snapshot.write_text("Changed body text.", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "snapshot or locator"):
                module.validate_theory_basis(framework, literature, [], work=work)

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
