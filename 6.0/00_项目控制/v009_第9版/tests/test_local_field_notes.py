"""Tests for narratively organized local source handoff."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_topic_funnel import funnel
import local_case_source as local
import topic_selection


class LocalFieldNotesTests(TestCase):
    def test_new_local_run_builds_traceable_field_notes_before_selection(self):
        with TemporaryDirectory() as directory:
            work = Path(directory)
            source_a, source_b = work / "a.txt", work / "b.txt"
            source_a.write_text("当时我在想换一种做法。\n家里人同意了。", encoding="utf-8")
            source_b.write_text("我也听说了那件事。", encoding="utf-8")
            sources = local.register(work, [source_a, source_b], None, None)
            config = {"discipline": "社会学", "theme": None}
            description = "一位参与者先询问同伴是否愿意改变做法再一起调整日常协作顺序"
            calls = []

            def invoke(folder, instruction, payload, *, web_allowed=False):
                calls.append(folder.name)
                self.assertIn("人物或场域的经历、转折、关系", instruction)
                first = folder.name == "M0001"
                loc = "L0002" if first else "L0001"
                event = {"locator": loc, "context": "此前已有交流", "action": description,
                         "result": "双方进行了尝试", "limits": "保留叙述来源"}
                report = {"accounts": [event]}
                if first:
                    report["accounts"].append({**event, "locator": "L0001", "action": "此前想尝试"})
                    report["narrative"] = [{"aspect": "当事人解释", "locator": "L0001",
                                            "text": "受访者回顾自己率先想到调整协作方式。"}]
                    report["quotes"] = [{"locator": "L0001", "text": "当时我在想换一种做法。"}]
                report["themes"] = [{"label": "协作", "locator": loc}]
                funnel.topic.write(folder / "request.json", {"payload": payload, "instruction": instruction})
                funnel.topic.write(folder / "result.json", report)
                (folder / "events.jsonl").write_text("{}", encoding="utf-8")
                return report, "extract", []

            def select(work, extracted, background, config):
                notes = funnel.topic.load(work / "field_notes.json")
                self.assertEqual(notes["interviews"]["M0001"]["event_ids"], ["M0001-2", "M0001-1"])
                self.assertEqual(notes["interviews"]["M0002"]["source_basis"], "event_summaries")
                self.assertEqual(notes["themes"], [{"label": "协作", "sources": [
                    {"file_id": "M0001", "locator": "L0002"}, {"file_id": "M0002", "locator": "L0001"},
                ]}])
                self.assertEqual(notes["repeated_wording"], [{"event_ids": ["M0001-1", "M0002-1"]}])
                self.assertNotIn("quotes", notes["interviews"]["M0001"])
                self.assertNotIn(str(source_a), str(notes))
                self.assertNotIn("保留叙述来源", str(notes))
                self.assertEqual(len(extracted), 3)
                return {"status": "selection_stub"}

            with patch.object(funnel, "invoke_stage", side_effect=invoke), \
                 patch.object(topic_selection, "read_background", return_value={}), \
                 patch.object(topic_selection, "select", side_effect=select):
                self.assertEqual(local.run_selection(work, sources, config)["status"], "selection_stub")
            self.assertEqual(calls, ["M0001", "M0002"])

    def test_notes_refuse_a_quote_with_wrong_paragraph(self):
        with self.assertRaisesRegex(ValueError, "quote does not match"):
            local.interview_notes({"quotes": [{"locator": "L0001", "text": "额外内容"}]},
                                  {"L0001": "访谈文字"}, [], "M0001")
