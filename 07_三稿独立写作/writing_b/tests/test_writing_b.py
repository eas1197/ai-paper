"""Offline unit & integration tests for the standalone writing_b (b.2) pipeline."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = MODULE_DIR / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from ingest import ingest_candidate_run, load_json  # noqa: E402
from outline_b import build_outline_request, save_outline, validate_outline  # noqa: E402
from draft_b import build_draft_request, check_manuscript, save_draft  # noqa: E402
from typeset_b import typeset_work_dir  # noqa: E402


def _make_fake_upstream(root: Path) -> Path:
    src = root / "fake_topic"
    att = src / "qualitative_framework/attempt_001"
    att.mkdir(parents=True)
    (src / "s08_topic.json").write_text(json.dumps({
        "stage": "S08",
        "question": "父母过去的资源投入如何成为主张成年子女照护义务的理由？",
        "design": "多案例文本比较。",
        "research_case": {
            "core_question": "父母过去的资源投入如何成为主张成年子女照护义务的理由？",
            "context": "家庭照护协商场景。",
            "hypotheses_or_propositions": ["内部线索1"],
        },
        "evidence_boundary": {"materials": "某字段仍未知"},
        "research_method": {"path": "online_qualitative"},
    }, ensure_ascii=False), encoding="utf-8")
    (src / "merged_literature.json").write_text(json.dumps({
        "rows": [
            {
                "article_id": "A_1111111111111111",
                "title": "代际互惠与家庭照护分工",
                "authors": ["王敏"],
                "journal": "社会学研究",
                "year": "2020",
                "abstract_summary": "探讨代际互惠规范与家庭照护。",
            },
            {
                "article_id": "A_2222222222222222",
                "title": "家庭协商中的道德账本与关系工作",
                "authors": ["李华"],
                "journal": "社会",
                "year": "2022",
                "abstract_summary": "分析关系工作与道德账本。",
            },
        ]
    }, ensure_ascii=False), encoding="utf-8")
    (att / "material_receipt.json").write_text(json.dumps({
        "materials": [
            {
                "material_id": "mat_case_01",
                "subject": "跨省陪诊争议家庭",
                "date": "2026-03-01",
                "context": "母亲在女儿拒绝全程陪妹妹跨省就医后提及教育支出。",
                "relation": "既往投入在异议后被激活",
                "locator": "公开帖文与回复",
                "limits": "单方叙述",
                "url": "https://example.org/case1",
            }
        ]
    }, ensure_ascii=False), encoding="utf-8")
    return src


def _sample_outline_v2() -> dict:
    return {
        "title": "道德账本的协商激活：父母既往投入如何成为成年子女照护义务的理由",
        "route": "qualitative",
        "target_words": 12000,
        "core_concept": "道德账本的协商激活（包含归账、核账与分流三个机制环节）",
        "core_argument": "父母既往投入并非自动生成照护义务，而是通过协商中的归账、核账与分流过程成为具体义务主张的道德理由。",
        "selections": {
            "problem": {"entry": "B", "question_type": "3", "significance": "1", "reason": "从具体陪诊争议切入家庭互惠机制"},
            "literature": {"organization": "C", "contribution_position": "1", "reason": "按视角推进拆为两组独立文献小节"},
            "framework": {"qualitative_logic": "2", "reason": "紧跟核心概念构建定性分析框架"},
            "analysis": {"structure": "1", "reason": "按核心概念拆分的机制环节展开"},
            "conclusion": {"policy": "2", "reason": "偏家庭社会学理论解释"},
        },
        "chapters": [
            {
                "module": "problem",
                "title": "问题的提出",
                "goal": "引出家庭照护协商中旧投入被援引的经验现象与核心问题",
                "target_words": 1200,
                "sections": [{"title": "研究问题", "paragraphs": ["提出家庭照护中的互惠争议"]}],
            },
            {
                "module": ["literature", "framework"],
                "title": "文献综述与分析框架",
                "goal": "分组展开文献逻辑关系并紧跟核心概念构建分析框架",
                "target_words": 3400,
                "sections": [
                    {"role": "literature", "title": "代际互惠与孝道伦理的规范解释", "paragraphs": ["梳理主流观点与分歧"]},
                    {"role": "literature", "title": "家庭协商与关系工作的互动视角", "paragraphs": ["梳理协商转向与推进"]},
                    {"role": "framework", "title": "分析框架：道德账本的协商激活", "paragraphs": ["界定核心概念并展开归账、核账与分流机制"]},
                ],
            },
            {
                "module": "method",
                "title": "研究方法与案例资料",
                "goal": "交代多案例文本比较设计与资料来源",
                "target_words": 1000,
                "sections": [{"title": "案例与资料", "paragraphs": ["交代跨家庭事件比较单元与文本来源"]}],
            },
            {
                "module": "analysis",
                "title": "机制分析",
                "goal": "按归账、核账与分流展开分析",
                "target_words": 5200,
                "sections": [{"title": "异议后的归账与边界争辩", "paragraphs": ["分析跨省陪诊争议中的归账过程"]}],
            },
            {
                "module": "conclusion",
                "title": "结论与讨论",
                "goal": "概括发现、对话理论并说明研究局限",
                "target_words": 1200,
                "sections": [{"title": "主要结论与讨论", "paragraphs": ["回应核心问题并展开理论对话"]}],
            },
        ],
    }


class WritingB2PipelineTest(unittest.TestCase):
    def test_end_to_end_b2_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_fake_upstream(tmp_path)
            work = tmp_path / "run_b2"

            manifest = ingest_candidate_run(src, work)
            self.assertEqual(manifest["route"], "qualitative")
            brief = load_json(work / "clean_brief.json")
            self.assertNotIn("evidence_boundary", brief)

            req = build_outline_request(work)
            self.assertEqual(req["stage"], "writing_b2_outline")

            res_outline = save_outline(work, _sample_outline_v2())
            self.assertEqual(res_outline["status"], "passed", res_outline)

            dreq = build_draft_request(work)
            self.assertEqual(dreq["stage"], "writing_b2_draft")

            good_md = """# 道德账本的协商激活：父母既往投入如何成为成年子女照护义务的理由

## 内容提要

本文考察父母过去的资源投入如何成为主张成年子女照护义务的理由。研究采用多案例文本比较方法，围绕跨省陪诊与家庭照护争议展开过程分析。研究提出道德账本的协商激活概念，指出父母既往投入并非静态地决定照护分工，而是通过协商互动中的归账、核账与分流三个环节发生作用。本文细化了代际互惠规范在日常家庭协商中的运作机制与条件边界。

**关键词**：代际互惠；既往投入；照护义务；道德账本

## 一、问题的提出

在家庭照护分工中，父母过去的资源投入常被亲属用来说明成年子女应当承担的照护责任（王敏，2020）。

## 二、文献综述与分析框架

### （一）代际互惠与孝道伦理的规范解释

代际互惠通常被视为维系家庭养老与照护合作的重要规范基础（王敏，2020）。

### （二）家庭协商与关系工作的互动视角

在日常照护协商中，家庭成员通过关系工作不断界定情感与金钱往来的意义（李华，2022）。

### （三）分析框架：道德账本的协商激活

紧接上述概念推进，本文将父母既往投入转化为照护义务理由的过程概括为道德账本的协商激活，并从归账、核账与分流三个维度展开分析（王敏，2020；李华，2022）。

## 三、研究方法与案例资料

本文基于公开家庭照护协商文本开展多案例比较（公开帖文，2026）。公开文本难以覆盖未写出的家庭日常细节。

## 四、机制分析

### （一）异议后的归账与边界争辩

在跨省陪诊争议中，母亲在女儿拒绝全程陪妹妹就医后提及教育支出，将过往投入引入当前照护请求的道义论证（公开帖文，2026）。

## 五、结论与讨论

### （一）主要结论与讨论

父母既往投入通过归账、核账与分流成为协商中的照护理由，而非机械决定最终分工（王敏，2020；李华，2022）。本研究受限于公开文本范围，有待后续访谈深化。
"""
            refs = [
                {"source_id": "A_1111111111111111", "marker": "王敏，2020", "entry": "王敏：《代际互惠与家庭照护分工》，《社会学研究》2020年。"},
                {"source_id": "A_2222222222222222", "marker": "李华，2022", "entry": "李华：《家庭协商中的道德账本与关系工作》，《社会》2022年。"},
                {"source_id": "mat_case_01", "marker": "公开帖文，2026", "entry": "公开帖文：《跨省陪诊争议家庭记录》，2026年3月1日。"},
            ]
            dres = save_draft(work, good_md, refs)
            self.assertEqual(dres["status"], "passed", dres)
            self.assertEqual(len(dres["distribution"]), 5)

            treport = typeset_work_dir(work)
            self.assertEqual(treport["status"], "passed", treport)

    def test_b2_gates_block_single_lit_section_and_qual_propositions(self):
        # 1. Single literature section blocked
        bad_lit = _sample_outline_v2()
        bad_lit["chapters"][1]["sections"] = [
            {"role": "literature", "title": "全部文献综述", "paragraphs": ["挤成一节"]},
            {"role": "framework", "title": "分析框架", "paragraphs": ["展开框架"]},
        ]
        errs1 = validate_outline(bad_lit, route="qualitative")
        self.assertTrue(any("至少2个独立分组小节" in e for e in errs1), errs1)

        # 2. Quantitative-style propositions in qualitative outline blocked
        bad_prop = _sample_outline_v2()
        bad_prop["chapters"][1]["sections"][2]["paragraphs"] = ["提出命题1和命题2"]
        errs2 = validate_outline(bad_prop, route="qualitative")
        self.assertTrue(any("定量式命题清单" in e for e in errs2), errs2)

        # 3. Low literature+framework ratio blocked
        bad_ratio = _sample_outline_v2()
        bad_ratio["chapters"][1]["target_words"] = 1200
        errs3 = validate_outline(bad_ratio, route="qualitative")
        self.assertTrue(any("占比过低" in e for e in errs3), errs3)

        # 4. Qualitative draft containing 命题1 blocked
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_fake_upstream(tmp_path)
            work = tmp_path / "run_b2"
            ingest_candidate_run(src, work)
            save_outline(work, _sample_outline_v2())
            bad_md = """# 测试稿

## 内容提要

本文考察照护义务。

**关键词**：代际；照护

## 一、问题的提出

第一，命题1指出旧投入会自动产生义务（王敏，2020）。
"""
            refs = [{"source_id": "A_1111111111111111", "marker": "王敏，2020", "entry": "王敏：《代际互惠》，《社会学研究》2020年。"}]
            report = check_manuscript(work, bad_md, refs)
            self.assertEqual(report["status"], "needs_revision")
            self.assertTrue(any("定量式命题/假设编号" in e for e in report["errors"]), report["errors"])


if __name__ == "__main__":
    unittest.main()
