"""Guard batch-wide review and native firsthand evidence in the 6.0C funnel."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import topic_funnel as funnel


class TopicFunnelTests(unittest.TestCase):
    def test_search_results_cannot_count_as_reading_and_mirrors_deduplicate(self):
        row = dict(id="M1", event_key="Firsthand account", domain="Housing",
                   url="https://www.reddit.com/r/example/comments/abc/story/",
                   locator="Original post, first paragraph", context="Shared housing",
                   action="Discussed the lock", result="Kept a copy",
                   social_tension="Access versus privacy", limits="One perspective")
        result = dict(url="https://fr.reddit.com/r/example/comments/abc/story/?sort=new",
                      ref_id="turn2search0", title="Story", snippet="Search snippet")
        search = dict(id="search", action={"type": "search"}, results=[result])
        viewed = dict(result, ref_id="turn3view0", snippet="Total lines: 189")
        opened = dict(id="open", action={"type": "other"}, results=[viewed])
        self.assertEqual(funnel.read_materials({"materials": [row]}, [search]), [])
        accepted = funnel.read_materials({"materials": [row]}, [search, opened])
        self.assertEqual(accepted[0]["open_event_id"], "open")
        self.assertEqual(len(funnel.inventory([*accepted, dict(
            accepted[0], id="M2", event_key="Same story in another locale", url=result["url"])])), 1)

    def test_breadth_has_separate_material_and_domain_gates(self):
        materials = {str(i): {"domain": str(i % 4)} for i in range(30)}
        self.assertFalse(funnel.breadth(materials))
        materials["29"]["domain"] = "Fifth domain"
        self.assertTrue(funnel.breadth(materials))
        materials.pop("0")
        self.assertFalse(funnel.breadth(materials))

    def test_review_must_compare_every_candidate_and_bind_the_complete_batch(self):
        batch = {str(i): {"question": str(i)} for i in range(10)}
        decisions = [{"id": key, "decision": "keep" if int(key) < 3 else "drop",
                      "reason": "Compare the strength of the empirical tension"} for key in batch]
        report = dict(input_sha256=funnel.topic.digest(batch), decisions=decisions,
                      shortlist=["0", "1", "2"])
        self.assertEqual(funnel.ranked(report, batch, maximum=3), ["0", "1", "2"])
        with self.assertRaisesRegex(ValueError, "every candidate"):
            funnel.ranked(dict(report, decisions=decisions[:9]), batch, maximum=3)
        with self.assertRaisesRegex(ValueError, "entire input batch"):
            funnel.ranked(dict(report, input_sha256=funnel.topic.digest({"0": batch["0"]})),
                          batch, maximum=3)

    def test_shortlist_is_never_filled_with_rejected_candidates(self):
        batch = {"1": {}, "2": {}, "3": {}}
        report = dict(input_sha256=funnel.topic.digest(batch), shortlist=["1"], decisions=[
            dict(id=key, decision="keep" if key == "1" else "drop", reason="Comparative judgment")
            for key in batch])
        self.assertEqual(funnel.ranked(report, batch, maximum=3), ["1"])
        with self.assertRaisesRegex(ValueError, "Shortlist"):
            funnel.ranked(dict(report, shortlist=list(batch)), batch, maximum=3)


    def test_candidate_material_references_compile_to_existing_event_ids(self):
        origin = dict(url="https://example.org/2", locator="Original post", action="Asked",
                      result="Agreed", social_tension="Mutual obligations")
        fact = {"key": "identified turning point"}
        field = {"discovery_event_ids": ["M1"], "observation_event_ids": ["M1"],
                 "candidates": [{"anchor_event_ids": ["M1", "M2"]}]}
        packet = {
            "exchange": {"field_selection": field, "candidate_screening": {
                "candidates": [{"event_ids": ["M1"]}]}},
            "reality": {"sources": []},
            "event_packet": {"sources": {}, "events": [
                {"identity": "observed event", "material_id": "M1", "facts": [fact]}]},
        }
        funnel.resolve_event_references(packet, {"M2": origin})
        self.assertEqual(field["discovery_event_ids"], ["observed event"])
        self.assertEqual(field["candidates"][0]["anchor_event_ids"], ["observed event", "M2"])
        self.assertIs(fact["key"], True)
        self.assertEqual(fact["key_label"], "identified turning point")
        self.assertEqual(packet["reality"]["sources"][0]["url"], origin["url"])
        self.assertEqual(packet["event_packet"]["events"][1]["facts"][0]["statement"], "Asked Agreed")


    def test_china_value_funnel_reviews_five_together_and_searches_only_two(self):
        candidates = {f"C{i}": {"question": str(i)} for i in range(10)}
        delivered = {}
        searched = []

        def invoke(folder, instruction, payload, **kwargs):
            stage = folder.name
            delivered[stage] = list(payload)
            if stage == "observe":
                return {}, stage, []
            if stage == "generate":
                return {}, stage, []
            keep = list(payload)[:{"screen_five": 5, "compare": 2, "select": 1}[stage]]
            return {"input_sha256": funnel.topic.digest(payload), "shortlist": keep,
                    "decisions": [{"id": key, "decision": "keep" if key in keep else "drop",
                                   "reason": "Comparative merits"} for key in payload]}, stage, []

        def literature(work, key, packet, **kwargs):
            self.assertNotIn("winner", kwargs)
            searched.append(key)
            return {"run_id": key, "packet": packet, "receipt_sha256": key}, "funnel_screened"

        with tempfile.TemporaryDirectory() as directory, \
             patch.object(funnel, "breadth", side_effect=[False, True]), \
             patch.object(funnel, "read_materials", return_value=[]), \
             patch.object(funnel, "candidate_packets", return_value=candidates), \
             patch.object(funnel, "invoke_stage", side_effect=invoke), \
             patch.object(funnel, "stage_literature", side_effect=literature), \
             patch.object(funnel, "open_formal_candidate",
                          return_value=("formal", "preliminary_review")) as formal:
            result = funnel.run_funnel(Path(directory))
            self.assertEqual(len(delivered["screen_five"]), 10)
            self.assertEqual(delivered["compare"], delivered["screen_five"][:5])
            self.assertEqual(set(searched), {"C0", "C1"})
            self.assertEqual(set(delivered["select"]), set(searched))
            self.assertEqual(result["winner"], "C0")
            self.assertTrue(formal.call_args.kwargs["direct"])


    def test_interim_review_records_limits_without_replacing_question(self):
        state = {"status": "preliminary_review", "question": "Original core", "history": []}
        advice = {"factual_errors": [], "argument_issues": [{"issue": "Competing interpretation"}],
                  "improvement_suggestions": ["Add comparisons"],
                  "evidence_boundary": {"inference": "No final allocation observed"}, "integrity": "clear"}
        funnel.topic.middle_advice(state, advice)
        self.assertEqual(state["status"], "design_review")
        self.assertEqual(state["question"], "Original core")
        funnel.topic.middle_advice(state, advice)
        self.assertEqual(state["status"], "supplemental")
        self.assertEqual(state["evidence_boundary"]["inference"], "No final allocation observed")

    def test_interim_integrity_hold_requires_concrete_evidence(self):
        state = {"status": "design_review", "question": "Original core", "history": []}
        advice = {"factual_errors": ["Factual discrepancy"], "argument_issues": [],
                  "improvement_suggestions": [], "evidence_boundary": "Only original records are usable",
                  "integrity": "unresolved"}
        with self.assertRaisesRegex(ValueError, "specific source"):
            funnel.topic.middle_advice(state, advice)
        advice["integrity_evidence"] = "Case C3 has no matching original file"
        funnel.topic.middle_advice(state, advice)
        self.assertEqual(state["status"], "design_review")
        self.assertEqual(state["integrity_hold"], advice["integrity_evidence"])
