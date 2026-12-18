from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import qual_materials
from qual_materials import digest, load, sha, write
from framework import FRAMEWORK_CONTEXT, analysis_matrix, validate_framework


class FrameworkTest(unittest.TestCase):
    def test_flow_labels_without_theoretical_reasoning_do_not_define_framework(self):
        with self.assertRaisesRegex(ValueError, "research reasoning"):
            validate_framework({"dimensions": [{"id": "apply", "name": "Apply"}]})

    def test_requires_bound_material_and_retains_negative_evidence(self):
        dimension = dict(id="proof", name="Proof", deduction="Theory", proposition="Prediction",
                         needed_material="Rule and exception", relationship="Conditions of use")
        framework = dict.fromkeys(FRAMEWORK_CONTEXT, "fixture")
        framework["dimensions"] = [dimension]
        receipt = {"phase": "framework_collection", "framework_sha256": digest(framework),
                   "status": "pending_independent_review", "materials": [
                       {"material_id": "M", "url": "https://example.org", "locator": "rule 1",
                        "kind": "official_rule"}]}
        finding = dict(dimension_id="proof", status="tentative", conclusion="Limited",
                       boundary="One case", unresolved="Enforcement unknown", alternatives="Discretion",
                       evidence=[{"material_id": "M", "relation": "counterexample", "reason": "Competing rule"}])
        matrix = analysis_matrix(framework, receipt, [finding])
        self.assertEqual(matrix["rows"][0]["evidence"][0]["relation"], "counterexample")
        self.assertEqual(matrix["theoretical_increment_status"], "proposed")
        with self.assertRaisesRegex(ValueError, "unresolved"):
            analysis_matrix(framework, receipt, [dict(finding, evidence=[])])


    def test_preliminary_and_directed_collection_use_everyday_accounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            write(run / "staged_topic.json", {})
            conversion = run / "conversion.json"
            framework_path = run / "framework.json"
            question = "How did the relationship change?"
            packet = dict(core_question=question, prior_question="Earlier question",
                          new_question="Qualitative question", theoretical_concern="Concern",
                          reason_for_conversion="Reason", framework="Approach", literature="Literature",
                          context="Setting")
            write(conversion, packet)
            framework = dict.fromkeys(FRAMEWORK_CONTEXT, "fixture")
            framework["core_question"] = question
            framework["dimensions"] = [
                dict(id="proof", name="Proof", deduction="Theory", proposition="Prediction",
                     needed_material="Action and exception", relationship="Conditions")
            ]
            write(framework_path, framework)
            manifest = {"run_id": run.name, "firsthand_observation": True,
                        "workload": {"11": {"native_search_actions": 5, "max_batches": 1,
                                            "timeout_seconds": 10}}}

            def invoke(executable, folder, prompt, schema, *, timeout):
                self.assertIn("豆瓣、微博、知乎、贴吧、小黑盒", prompt)
                self.assertIn("切换其他平台", prompt)
                self.assertIn("互动", prompt)
                self.assertIn("result", load(schema)["properties"]["materials"]["items"]["required"])
                if folder.parent.name == "qualitative_framework":
                    self.assertIn("Action and exception", prompt)
                for name in ("events.jsonl", "response.json"):
                    (folder / name).write_text("fixture", encoding="utf-8")
                return 0

            def replay(folder, budget):
                return {"status": "pending_independent_review", "tool_events": 1,
                        "events_sha256": sha(folder / "events.jsonl"),
                        "response_sha256": sha(folder / "response.json"),
                        "notes": ["Platform opened"], "gaps": [],
                        "materials": [dict(material_id="M", path="online_qualitative",
                                           kind="actor_statement", action="Action", result="Result")]}

            args = ["qual", "--dev-run", str(run), "--attempt", "attempt_001",
                    "--conversion", str(conversion)]
            with patch.object(qual_materials, "research_run", return_value=manifest), \
                 patch.object(qual_materials, "cli_executable", return_value="unused"), \
                 patch.object(qual_materials, "invoke", side_effect=invoke) as calls, \
                 patch.object(qual_materials, "read_materials", side_effect=replay):
                for area, phase, options in (
                        ("qualitative", "preliminary", []),
                        ("qualitative_framework", "framework_collection", ["--framework", str(framework_path)])):
                    with patch.object(sys, "argv", args + options):
                        qual_materials.main()
                    receipt = load(run / area / "attempt_001/material_receipt.json")
                    self.assertEqual(receipt["firsthand_search"], {"material_ids": ["M"], "phase": phase})
                self.assertEqual(calls.call_count, 2)
