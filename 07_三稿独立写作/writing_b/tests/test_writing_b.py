"""Offline unit & integration tests for the standalone writing_b pipeline."""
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
        "question": "同类小区推行财务公开后为何分化出高信任与溃散两种结果？",
        "design": "跨城多案例比较。",
        "research_case": {
            "core_question": "同类小区推行财务公开后为何分化出高信任与溃散两种结果？",
            "context": "商品房小区脱离包干制物业并推进业主自治。",
            "hypotheses_or_propositions": ["命题1：单纯信息公开不等于制度信任。"],
        },
        "evidence_boundary": {"materials": "某字段仍未知"},
        "research_method": {"path": "online_qualitative"},
    }, ensure_ascii=False), encoding="utf-8")
    (src / "merged_literature.json").write_text(json.dumps({
        "rows": [
            {
                "article_id": "A_1111111111111111",
                "title": "城市社区治理：基本模式及其治理绩效",
                "authors": ["陈鹏"],
                "journal": "社会学研究",
                "year": "2016",
                "abstract_summary": "探讨社区政体与业主自治。",
            },
            {
                "article_id": "A_2222222222222222",
                "title": "地方政府部门如何规避风险？",
                "authors": ["王明"],
                "journal": "管理世界",
                "year": "2023",
                "abstract_summary": "分析基层避责与程序兜底。",
            },
        ]
    }, ensure_ascii=False), encoding="utf-8")
    (att / "material_receipt.json").write_text(json.dumps({
        "materials": [
            {
                "material_id": "mat_case_01",
                "subject": "甲小区业委会",
                "date": "2026-10-01",
                "context": "甲小区实行独立账户与公开开标。",
                "relation": "高信任稳态案例",
                "locator": "公开报道全文",
                "limits": "正面报道仍有未核实边界",
                "url": "https://example.org/case1",
            }
        ]
    }, ensure_ascii=False), encoding="utf-8")
    (att / "case1.txt").write_text("甲小区业委会主任表示，所有公共收益均单独入账并由街道现场见证开标。", encoding="utf-8")
    return src


def _sample_outline() -> dict:
    return {
        "title": "财务公开为何走向分化：城市商品房小区控制权重构的多案例比较",
        "route": "qualitative",
        "target_words": 10000,
        "core_argument": "财务公开能否形成制度信任，取决于社区内部财权与程序隔离以及基层行政程序兜底的共同作用。",
        "selections": {
            "problem": {"entry": "A", "question_type": "1", "significance": "3", "reason": "正反例分化明显"},
            "literature": {"organization": "B", "contribution_position": "1", "reason": "透明治理存在正反观点分歧"},
            "framework": {"qualitative_logic": "2", "reason": "采用预设分析框架解释多案例分化"},
            "analysis": {"structure": "1", "reason": "按理论框架分层面展开"},
            "conclusion": {"policy": "1", "reason": "兼具理论对话与社区治理政策启示"},
        },
        "chapters": [
            {
                "module": "problem",
                "title": "问题的提出",
                "goal": "引出同类财务公开导致不同结果的反常现象并提出核心差异问题",
                "target_words": 1200,
                "sections": [{"title": "研究问题", "paragraphs": ["提出小区自治分化现象与核心问题"]}],
            },
            {
                "module": ["literature", "framework"],
                "title": "文献综述与分析框架",
                "goal": "梳理分歧观点并提出分析框架",
                "target_words": 2600,
                "sections": [
                    {"title": "既有文献评述", "paragraphs": ["比较透明治理与基层避责两条脉络"]},
                    {"title": "分析框架", "paragraphs": ["构建财权隔离与风险兜底的交互框架"]},
                ],
            },
            {
                "module": "method",
                "title": "研究方法与案例介绍",
                "goal": "交代跨城多案例比较设计与资料来源",
                "target_words": 1200,
                "sections": [{"title": "案例选择与资料", "paragraphs": ["介绍案例比较维度与公开报道资料"]}],
            },
            {
                "module": "analysis",
                "title": "机制分析",
                "goal": "分层面展示正反案例",
                "target_words": 3800,
                "sections": [{"title": "财权与程序隔离", "paragraphs": ["对比甲小区公开开标过程"]}],
            },
            {
                "module": "conclusion",
                "title": "结论与讨论",
                "goal": "概括发现、对话理论并交代局限",
                "target_words": 1200,
                "sections": [{"title": "主要结论", "paragraphs": ["回应核心问题并讨论政策启示"]}],
            },
        ],
    }


class WritingBPipelineTest(unittest.TestCase):
    def test_end_to_end_ingest_outline_draft_and_css_typeset(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_fake_upstream(tmp_path)
            work = tmp_path / "run_b"

            manifest = ingest_candidate_run(src, work)
            self.assertEqual(manifest["route"], "qualitative")
            brief = load_json(work / "clean_brief.json")
            self.assertNotIn("evidence_boundary", brief)
            self.assertNotIn("limits", brief["empirical_materials"][0])
            self.assertEqual(len(brief["raw_case_texts"]), 1)

            req = build_outline_request(work)
            self.assertEqual(req["stage"], "writing_b_outline")

            res_outline = save_outline(work, _sample_outline())
            self.assertEqual(res_outline["status"], "passed", res_outline)
            self.assertTrue((work / "细纲.md").is_file())

            dreq = build_draft_request(work)
            self.assertEqual(dreq["stage"], "writing_b_draft")

            good_md = """# 财务公开为何走向分化：城市商品房小区控制权重构的多案例比较

## 内容提要

本文考察城市商品房小区摆脱包干制物业并推行财务公开后为何分化出高信任运转与业委会溃散两种结果。研究采用跨城多案例比较方法，系统分析社区内部财权与程序安排以及基层行政履职风险兜底的交互作用。研究发现，单纯提高账目信息披露密度难以自动形成制度信任；只有通过独立账户与低成本核查程序切断代理人套利空间，并获得街镇依法程序见证与联动进驻支持，业主自治才能跨过转型摩擦期并维持稳态。本文补充了社区治理与基层避责文献的适用边界，为完善物业资金监管与基层协同治理提供经验依据。

**关键词**：商品房小区；财务公开；制度信任；程序隔离；基层兜底

## 一、问题的提出

城市商品房小区从包干制转向业主自治的过程中，业委会为核心的社区政体常被视为改善治理绩效的重要机制（陈鹏，2016）。然而在相似的财务公开诉求下，不同小区却分化出持续稳态与迅速溃散两种截然不同的结局。

## 二、文献综述与分析框架

### （一）既有文献评述

围绕社区治理绩效与基层政府应对方式，既有讨论强调社区自治结构与基层风险规避逻辑的共同作用（陈鹏，2016；王明，2023）。

### （二）分析框架

制度信任的建立依赖社区内部的财权隔离机制与外部基层行政的程序兜底。

## 三、研究方法与案例介绍

本文采用多案例比较研究方法，资料来自公开媒体深度报道与实地访谈文本（甲小区报道，2026）。研究样本主要来自公开报道案例，难以覆盖全部未公开的内部协商细节。

## 四、机制分析

### （一）财权与程序隔离

甲小区业委会通过公共收益单独入账与街道现场见证开标，降低了普通业主的核验成本（甲小区报道，2026）。

## 五、结论与讨论

### （一）主要结论

社区内部财权与程序隔离以及基层行政程序兜底共同塑造了财务公开后的治理分化（陈鹏，2016；王明，2023）。研究局限在于公开报道对未见报的日常摩擦覆盖有限。
"""
            refs = [
                {
                    "source_id": "A_1111111111111111",
                    "marker": "陈鹏，2016",
                    "entry": "陈鹏，2016，《城市社区治理：基本模式及其治理绩效》，《社会学研究》第3期。",
                },
                {
                    "source_id": "A_2222222222222222",
                    "marker": "王明，2023",
                    "entry": "王明，2023，《地方政府部门如何规避风险？》，《管理世界》第5期。",
                },
                {
                    "source_id": "mat_case_01",
                    "marker": "甲小区报道，2026",
                    "entry": "公开报道：《甲小区自治实践实录》，2026年10月1日。",
                },
            ]
            dres = save_draft(work, good_md, refs)
            self.assertEqual(dres["status"], "passed", dres)

            treport = typeset_work_dir(work)
            self.assertEqual(treport["status"], "passed", treport)
            self.assertGreaterEqual(treport["footnote_count"], 5)
            self.assertEqual(treport["footnote_numbering"]["format"], "decimalEnclosedCircle")
            self.assertEqual(treport["footnote_numbering"]["restart"], "eachPage")

    def test_language_and_outline_hard_gates_block_bad_inputs(self):
        bad_outline = _sample_outline()
        bad_outline["chapters"][3]["sections"][0]["title"] = "同案替手及其证据缺项"
        errs = validate_outline(bad_outline, route="qualitative")
        self.assertTrue(any("审计式表述" in e for e in errs))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_fake_upstream(tmp_path)
            work = tmp_path / "run_b"
            ingest_candidate_run(src, work)
            save_outline(work, _sample_outline())

            bad_md = """# 测试稿

## 内容提要

本文考察小区治理，但具体结果仍未知。

**关键词**：小区；自治

## 一、问题的提出

陈鹏（2016）指出社区政体很重要。另一项研究表明基层存在避责现象（王明，2023）。现有研究都忽略了这一点，且据称内部情况仍未核实（陈鹏，2016）。
"""
            refs = [
                {"source_id": "A_1111111111111111", "marker": "陈鹏，2016", "entry": "陈鹏，2016，《城市社区治理》，《社会学研究》第3期。"},
                {"source_id": "A_2222222222222222", "marker": "王明，2023", "entry": "王明，2023，《地方政府部门如何规避风险？》，《管理世界》第5期。"},
            ]
            report = check_manuscript(work, bad_md, refs)
            self.assertEqual(report["status"], "needs_revision")
            joined = "\n".join(report["errors"])
            self.assertIn("防御/审计套话", joined)
            self.assertIn("禁止中文作者开头", joined)
            self.assertIn("禁止研究载体开头", joined)
            self.assertIn("禁止的贬低/夸大套话", joined)


if __name__ == "__main__":
    unittest.main()
