"""Unit tests for v009 question tracks, merged review, and ranking."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import topic_incubator as inc


def sample_probe(pid="P1", op="boundary_reversal", mkey="time_extension_channel"):
    return {
        "probe_id": pid,
        "operator": op,
        "mechanism_key": mkey,
        "observable_change": "学校延长在校时长后，不同家庭对校外辅导与择校的依赖发生转移",
        "material_clue": "前后作息表与家长/学校关于延时服务安排的公开记录",
        "falsifier": "无论在校时长如何变化，家庭投入渠道均无结构性转移",
    }


def sample_card(question="学校统一安排晚自习时间是否会影响不同阶层学生的学习？", exp=5, feas=3, rec="adopt"):
    return {
        "theory_origin": "教育分层中的学校机会分配与家庭资源补偿。",
        "verified_change": "待核实：不同学校晚自习收费、编班与学生分时段补习记录。",
        "research_question": question,
        "research_design": {
            "competing_explanations": [
                "校内统一辅导替代了家庭购买的课外补习，从而缩小阶层差距。",
                "优势家庭通过择校或将补习转移到周末与假期，维持或拉大差距。",
            ],
            "comparison_axis": "对比寄宿与走读、免费统一供给与收费分层编班的学校安排。",
            "outcome_observation": "追踪实施前后学生的分时段学习支持、校外补习投入与学业变化。",
        },
        "next_distinguishing_evidence": "配对收集不同供给模式学校的前后作息与学生投入记录。",
        "recommendation": rec,
        "statements": [
            {"text": "MMI/EMI 关注高学段竞争维持不平等。", "kind": "fact_premise"},
            {"text": "学校接管晚间时间后，优势家庭可能把补习转移到周末。", "kind": "testable_proposition"},
            {"text": "需核对可比的前后作息表与校际供给记录。", "kind": "material_clue"},
        ],
        "explanatory_score": exp,
        "feasibility_score": feas,
    }


class TopicIncubatorTest(unittest.TestCase):
    def test_five_operators_and_probe_deduplication(self):
        self.assertEqual(len(inc.OPERATORS), 5)
        p1 = sample_probe("P1", "boundary_reversal", "school_time_shift")
        p2 = sample_probe("P2", "stage_shift", "school_time_shift")
        p3 = sample_probe("P3", "cost_holder_shift", "cost_transfer")
        unique, merged = inc.deduplicate_probes([p1, p2, p3])
        self.assertEqual([p["probe_id"] for p in unique], ["P1", "P3"])
        self.assertEqual(merged, ["P2"])

    def test_rejects_narrowing_and_keeps_question_stable_unless_phenomenon_shifts(self):
        prior = "学校统一安排晚自习时间是否会影响不同阶层学生的学习？"

        bad_narrow = {
            "trigger": "counterexample",
            "mode": "narrow_scope_only",
            "prior_question": prior,
            "question_changed": True,
            "revised_question": "在某省免费非寄宿公办初二学生中，晚自习如何影响学习？",
            "reason": "排除寄宿与收费学生以减少干扰",
        }
        verdict = inc.validate_revision_step(bad_narrow)
        self.assertFalse(verdict["allowed"])
        self.assertIn("禁止防御性收缩", verdict["reason"])

        # Design update only: question stays unchanged
        design_only = {
            "trigger": "counterexample",
            "mode": "absorb_as_comparison",
            "prior_question": prior,
            "question_changed": False,
            "revised_question": "",
            "added_explanatory_gain": "把寄宿与走读差异转化为检验家庭补习转移的比较轴",
            "comparison_axis": "走读（保留校外补习空间）vs 寄宿（校内全面接管时间）",
            "distinguishes_explanations": True,
            "reason": "吸收反例更新比较设计，主问题保持不变",
        }
        self.assertTrue(inc.validate_revision_step(design_only)["allowed"])

        # Secretly rewriting question when question_changed=False must fail
        sneaky_rewrite = dict(design_only, revised_question="学校收费与编班如何影响补习转移？")
        self.assertFalse(inc.validate_revision_step(sneaky_rewrite)["allowed"])

        # Explicit question change requires new question AND question_change_reason
        shift_missing_reason = {
            "trigger": "counterexample",
            "mode": "elevate_mechanism",
            "prior_question": prior,
            "question_changed": True,
            "revised_question": "学校统一安排晚自习时间是否会拉大不同阶层学生的睡眠负担差距？",
            "added_explanatory_gain": "聚焦学习时长外的健康代价分化",
            "comparison_axis": "走读通勤耗时长与寄宿校内就寝的家庭对比",
            "distinguishes_explanations": True,
            "reason": "现场材料显示主要分化发生在睡眠而非学习支持",
        }
        self.assertFalse(inc.validate_revision_step(shift_missing_reason)["allowed"])

        valid_shift = dict(
            shift_missing_reason,
            question_change_reason="核查显示晚自习主要挤压睡眠并产生阶层分化，研究对象从学习转向睡眠负担。",
        )
        self.assertTrue(inc.validate_revision_step(valid_shift)["allowed"])

        # Defer keeps main question unchanged
        good_defer = {
            "trigger": "neighbor_paper",
            "mode": "defer",
            "prior_question": prior,
            "question_changed": False,
            "revised_question": "",
            "reason": "待核对近邻论文原文覆盖范围",
        }
        self.assertTrue(inc.validate_revision_step(good_defer)["allowed"])
        bad_defer = dict(good_defer, question_changed=True, revised_question="换个年级问")
        self.assertFalse(inc.validate_revision_step(bad_defer)["allowed"])

    def test_card_requires_structured_research_design_and_ranking_respects_defer(self):
        self.assertTrue(inc.validate_question_card(sample_card()))
        missing_design = sample_card()
        del missing_design["research_design"]
        self.assertFalse(inc.validate_question_card(missing_design))

        strong_deferred = sample_card("高解释力核心问题", exp=5, feas=2, rec="defer")
        easy_narrow = sample_card("好交差但解释力低的窄题", exp=2, feas=5, rec="adopt")
        ranked = inc.rank_cards([easy_narrow, strong_deferred])
        self.assertEqual(ranked["ranked"][0]["research_question"], "高解释力核心问题")
        self.assertTrue(ranked["ranked"][0].get("blocked_by_material"))
        self.assertIsNone(ranked["recommended_primary"])

        empty = inc.rank_cards([])
        self.assertEqual(empty["ranked"], [])
        self.assertIsNone(empty["recommended_primary"])
        self.assertTrue(empty["zero_card_reason"])

    def test_quant_card_requires_one_core_outcome_and_supported_relationship(self):
        card = sample_card("统一晚自习安排与学生的校外补习时长有何关系？")
        card.update(paradigm="quant", next_distinguishing_evidence=["核对作息调整前后校外补习时长的可比性。"])
        design = card["research_design"]
        design.update(core_outcome="每周校外补习时长", outcome_observation="比较每周校外补习小时数。")
        for relation in ("main_effect", "mediation", "moderation"):
            with self.subTest(relation=relation):
                design["relation_type"] = relation
                self.assertTrue(inc.validate_question_card(card, "quant"))
        self.assertFalse(inc.validate_question_card(card, "qual"))
        design["relation_type"] = "correlation"
        self.assertFalse(inc.validate_question_card(card))
        design["relation_type"] = "main_effect"
        for outcome in ("", ["校外补习时长", "睡眠质量"]):
            with self.subTest(outcome=outcome):
                design["core_outcome"] = outcome
                self.assertFalse(inc.validate_question_card(card))

    def test_qual_card_requires_a_focus_and_short_evidence_checklist(self):
        card = sample_card("学校统一晚自习后，家长怎样重新安排孩子的校外补习？")
        card.update(paradigm="qual", next_distinguishing_evidence=["核对家长访谈与一周补习安排记录。"])
        design = card["research_design"]
        design["outcome_observation"] = "追踪家长改期、换机构或退出补习的过程。"
        for focus in ("process", "action_strategy", "rule_operation"):
            with self.subTest(focus=focus):
                design["focus"] = focus
                self.assertTrue(inc.validate_question_card(card))
        design["focus"] = "main_effect"
        self.assertFalse(inc.validate_question_card(card))
        design["focus"] = "action_strategy"
        self.assertIsNotNone(inc.rank_cards([card])["recommended_primary"])
        for evidence in ([], ["  "], ["核查材料"] * 4, "旧版文本"):
            with self.subTest(evidence=evidence):
                self.assertFalse(inc.validate_question_card(dict(card, next_distinguishing_evidence=evidence)))

    def test_second_round_requires_hard_evidence_and_continues_same_question(self):
        merged = {
            "trigger": "merged_review",
            "mode": "absorb_as_comparison",
            "prior_question": "统一晚自习与校外补习时长有何关系？",
            "revised_question": "",
            "reason": "合并寄宿、收费和分班线索",
            "added_explanatory_gain": "区分时间替代与分层供给",
            "comparison_axis": "寄宿安排、收费和分班方式",
            "distinguishes_explanations": True,
        }
        self.assertTrue(inc.validate_revision_steps([merged]))
        self.assertFalse(inc.validate_revision_steps([]))
        followup = dict(merged, trigger="counterexample")
        self.assertFalse(inc.validate_revision_steps([merged, followup]))
        followup["hard_evidence"] = "A 校实施记录第 3 页确认所谓统一晚自习实际采取自愿报名。"
        self.assertTrue(inc.validate_revision_steps([merged, followup]))
        neighbor = dict(followup, trigger="neighbor_paper", hard_evidence="近邻论文第 7 页覆盖同一问题及比较。")
        self.assertTrue(inc.validate_revision_steps([merged, neighbor]))
        self.assertFalse(inc.validate_revision_steps([merged, dict(followup, trigger="evidence_gap")]))
        self.assertFalse(inc.validate_revision_steps([merged, dict(followup, prior_question="另一问句")]))
        self.assertFalse(inc.validate_revision_steps([merged, followup, neighbor]))

    def test_prompt_combines_stressors_and_offers_explicit_or_automatic_track(self):
        clues = ["寄宿与走读差异", "收费与免费差异", "分班方式"]
        prompt = inc.build_stress_test_prompt("教育与阶层", clues)
        for expected in [
            "教育与阶层", *clues, "用一句普通人能复述的话", "research_design",
            "1 条合并审查记录", "merged_review", "hard_evidence", "question_changed 默认 false",
            "next_distinguishing_evidence 用 1–3 条", "main_effect", "rule_operation",
        ]:
            self.assertIn(expected, prompt)
        self.assertEqual(inc.INCUBATOR_BUDGET_DEFAULT["max_rounds"], 2)
        self.assertIn("core_outcome", inc.build_stress_test_prompt("教育", clues, paradigm="quant"))
        qual = inc.build_stress_test_prompt("教育", clues, paradigm="qual")
        self.assertIn("action_strategy", qual)
        self.assertNotIn("core_outcome", qual)
        with self.assertRaises(ValueError):
            inc.build_stress_test_prompt("教育", clues, paradigm="other")


if __name__ == "__main__":
    unittest.main()
