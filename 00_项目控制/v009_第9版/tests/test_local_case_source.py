"""Regression coverage for the local two-question entry."""
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from test_topic_funnel import funnel
import local_case_source as local


class LocalCaseSourceTests(TestCase):
    def test_two_candidates_use_existing_literature_and_terminal_decision(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            path = work / "interview.txt"
            path.write_text("One account", encoding="utf-8")
            config = local.register(work, [path], None, None)
            calls = []

            def invoke(folder, instruction, payload, *, web_allowed=False):
                calls.append((folder.name, web_allowed))
                if folder.name == "M0001":
                    return {"accounts": [{"locator": "L0001"}]}, "extract", []
                if folder.name == "select":
                    return {"input_sha256": funnel.topic.digest(payload), "shortlist": ["C02"],
                            "decisions": [{"id": "C01", "decision": "drop", "reason": "Covered"},
                                          {"id": "C02", "decision": "keep", "reason": "Gap"}]}, "review", []
                return {}, "author", []

            def literature(work, key, packet):
                return {"run_id": key, "receipt_sha256": key, "packet": packet}, "funnel_screened"

            with patch.object(funnel, "invoke_stage", side_effect=invoke), \
                 patch.object(funnel, "candidate_packets", return_value={"C01": {}, "C02": {}}), \
                 patch.object(funnel, "stage_literature", side_effect=literature) as search, \
                 patch.object(funnel, "open_formal_candidate") as formal:
                result = local.run(work, config)
            self.assertEqual(result["winner"], "C02")
            self.assertEqual([call.args[1] for call in search.call_args_list], ["C01", "C02"])
            self.assertEqual(calls, [("M0001", False), ("background", True),
                                     ("generate", False), ("select", False)])
            formal.assert_not_called()
            self.assertEqual(local.register(work, [], None, None), config)
