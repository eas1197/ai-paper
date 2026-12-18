"""Offline unit & integration tests for the standalone writing_b (b.3) pipeline."""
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
from pipeline_b import inspect_status, start_from_topic  # noqa: E402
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


def _sample_outline_v3() -> dict:
    return {
        "title": "既往投入的义务化援引：家庭照护协商中的资源、角色与边界",
        "route": "qualitative",
        "target_words": 15000,
        "core_concept": "既往投入的义务化援引",
        "framework_layers": [
            {"layer": "投入的道德再界定", "derivation": "由概念中“既往投入”并非现成欠条推出：投入必须先在互动中被重新界定为义务理由"},
            {"layer": "援引主张的角色结构", "derivation": "由概念中“援引”发生在亲属关系中推出：不同角色分合改写主张说服力"},
            {"layer": "义务回应与分工分流", "derivation": "由概念中“义务化”只是单方主张推出：最终分工取决于子女回应与替代条件"},
        ],
        "core_argument": "父母既往投入并非自动生成照护义务，而是顺着投入再界定、角色分合与回应分流三个由概念推出的环节转化为具体分工或僵局。",
        "selections": {
            "problem": {"entry": "B", "question_type": "3", "significance": "1", "reason": "从具体陪诊争议切入家庭互惠机制"},
            "literature": {"organization": "C", "contribution_position": "1", "reason": "按视角推进拆为两组独立文献小节"},
            "framework": {
                "qualitative_logic": "2",
                "derivation_mode": "1",
                "reason": "由核心概念内在要件一步步推出三层分析框架",
            },
            "analysis": {"structure": "1", "reason": "三层框架一一对应三章经验分析，每章内部四步推演"},
            "conclusion": {"policy": "2", "reason": "偏家庭社会学理论解释"},
        },
        "chapters": [
            {
                "module": "problem",
                "title": "问题的提出",
                "goal": "引出家庭照护协商中旧投入被援引的经验现象与核心问题",
                "target_words": 1500,
                "sections": [{"title": "研究问题", "paragraphs": ["提出家庭照护中的互惠争议"]}],
            },
            {
                "module": ["literature", "framework"],
                "title": "文献综述与分析框架",
                "goal": "分组展开文献逻辑关系并从核心概念推演出三层分析框架",
                "target_words": 4200,
                "sections": [
                    {"role": "literature", "title": "代际互惠与孝道伦理的规范解释", "paragraphs": ["梳理主流观点与分歧"]},
                    {"role": "literature", "title": "家庭协商与关系工作的互动视角", "paragraphs": ["梳理协商转向与推进"]},
                    {"role": "framework", "title": "分析框架：既往投入的义务化援引", "paragraphs": ["界定核心概念并由概念要件推演出三层机制"]},
                ],
            },
            {
                "module": "method",
                "title": "研究方法与案例资料",
                "goal": "交代多案例文本比较设计、适用性与编码方式",
                "target_words": 1200,
                "sections": [{"title": "分析单元与案例资料", "paragraphs": ["交代跨家庭事件比较单元与文本来源"]}],
            },
            {
                "module": "analysis",
                "title": "投入如何进入议程：异议触发与选择性激活",
                "goal": "对应框架第一层：先交代典型经过再对比推出激活条件",
                "target_words": 2300,
                "sections": [{"title": "从日常沉默到异议后的道德归账", "paragraphs": ["先还原跨省陪诊经过再推演条件分化"]}],
            },
            {
                "module": "analysis",
                "title": "谁在向谁主张：五重角色分合与道德张力",
                "goal": "对应框架第二层：先交代角色错位过程再对比推出张力差异",
                "target_words": 2300,
                "sections": [{"title": "跨对象转嫁与同辈问责的对照", "paragraphs": ["先还原跨对象转嫁经过再推演角色对称性"]}],
            },
            {
                "module": "analysis",
                "title": "义务如何落地或受阻：分层回应与替代分流",
                "goal": "对应框架第三层：先交代回应拉锯再推演替代条件与协议化解",
                "target_words": 2300,
                "sections": [{"title": "承认受益与拒绝指派的边界调节", "paragraphs": ["先还原边界拉锯过程再推演护工与调解条件"]}],
            },
            {
                "module": "conclusion",
                "title": "结论与讨论",
                "goal": "概括发现、对话理论并在末段简短说明局限",
                "target_words": 1200,
                "sections": [{"title": "主要结论与讨论", "paragraphs": ["回应核心问题、展开理论对话并在末段交代后续方向"]}],
            },
        ],
    }


class WritingB3PipelineTest(unittest.TestCase):
    def test_argument_and_mixed_tasks_survive_serialized_requests(self):
        for route in ("qualitative", "quantitative"):
            with self.subTest(route=route), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                brief = {"route": route, "research_question": "谁承担照护？",
                         "propositions_or_hypotheses": ["H1"] if route == "quantitative" else [],
                         "literature": [{"abstract_locator": "第17页", "abstract_excerpt": "跨户照护"}]}
                outline = _sample_outline_v3()
                outline["route"] = route
                chapter = outline["chapters"][3]
                chapter["transition"] = "从责任的提出转向实际分工"
                if route == "quantitative":
                    brief["quantitative_results"] = [{"model": "M2", "coef": -0.17}]
                    task, ref = "比较 M2 的估计值 -0.17 与 H1 的方向", "表2第3列"
                else:
                    task, ref = "用“我去了两次”引出陪诊次数与长期分工的差异", "访谈甲第8段"
                chapter["sections"][0]["paragraphs"] = [{"task": task, "sources": [ref]}]
                for name, data in (("clean_brief", brief), ("outline", outline)):
                    (work / (name + ".json")).write_text(json.dumps(data), encoding="utf8")
                build_outline_request(work)
                build_draft_request(work)
                plan = load_json(work / "outline_request.json")
                draft = load_json(work / "draft_request.json")
                for key in ("core_argument", "transition", "并列", "递进"):
                    self.assertIn(key, plan["instruction"])
                self.assertEqual(draft["outline"], outline)
                self.assertEqual(draft["clean_brief"]["literature"], brief["literature"])
                self.assertTrue(draft["language_library"]["rules"]["outline_to_prose"])
                self.assertIn("outline_to_prose", draft["instruction"])
                if route == "quantitative":
                    for req in (plan, draft):
                        self.assertEqual(req["clean_brief"]["quantitative_results"], brief["quantitative_results"])
                self.assertEqual(load_json(work / "clean_brief.json"), brief)

    def test_qualitative_reasoning_survives_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = _make_fake_upstream(Path(tmp))
            work = Path(tmp) / "writing"
            lit = src / "merged_literature.json"
            data = load_json(lit)
            data["rows"][0].update(abstract_excerpt="摘要原句", abstract_locator="首页", reading_mode="abstract_only")
            lit.write_text(json.dumps(data), encoding="utf-8")
            ingest_candidate_run(src, work)
            frozen = load_json(work / "clean_brief.json")
            request = build_outline_request(work, target_words=17000, logic_mode=False)
            brief = request["clean_brief"]
            self.assertEqual(brief["provisional_explanations"], frozen["propositions_or_hypotheses"])
            self.assertEqual(brief["literature"][0]["abstract_locator"], "首页")
            self.assertEqual(brief["literature"][0]["abstract_excerpt"], "摘要原句")
            self.assertEqual(brief["research_question"], frozen["research_question"])
            self.assertIn("共同评述", request["instruction"])
            self.assertNotIn("一层对一点", request["instruction"])
            outline = _sample_outline_v3()
            outline["framework_layers"].pop()
            sel = outline["selections"]
            sel["framework"].update(derivation_mode="4", reason="同一行为的关系解释")
            sel["analysis"]["structure"] = "3"
            sel["literature"]["reason"] = "两种解释的共同前提"
            result = save_outline(work, outline)
            self.assertEqual(result["errors"], [])
            draft = build_draft_request(work)
            self.assertEqual(draft["outline"]["selections"], sel)
            self.assertNotIn("propositions_or_hypotheses", draft["clean_brief"])
            self.assertEqual(load_json(work / "clean_brief.json"), frozen)
            self.assertIn("跨研究推导", (work / "细纲.md").read_text(encoding="utf8"))

    def test_section_composition_and_legacy_can_share_a_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "writing"
            ingest_candidate_run(_make_fake_upstream(Path(tmp)), work)
            req = build_outline_request(work, logic_mode=False)
            self.assertIn("composition_note", req["instruction"])
            self.assertIn("argument_units", req["instruction"])
            plan = _sample_outline_v3()
            sec = plan["chapters"][1]["sections"][0]
            sec.pop("paragraphs")
            sec.update(composition_note="先让两个家庭把各自的经历讲完，放在一起再讨论。",
                       argument_units=[dict(purpose="解释求助对象的改变",
                                            development="起初姐姐接送，后来弟弟换班。两人对旧事有不同理解。",
                                            sources=["甲访谈第6行", "乙访谈第9行"],
                                            editorial_notes="编辑私注")])
            self.assertEqual(save_outline(work, plan)["errors"], [])
            text = (work / "细纲.md").read_text("utf8")
            draft = build_draft_request(work)
            view = draft["outline"]["chapters"][1]["sections"][0]
            for value in (sec["composition_note"], sec["argument_units"][0]["development"],
                          "甲访谈第6行", "乙访谈第9行"):
                self.assertIn(value, text)
                self.assertIn(value, str(view))
            self.assertNotIn("编辑私注", str(view))
            self.assertNotIn("paragraphs", view)
            self.assertIn("梳理协商转向与推进", str(draft))
            self.assertEqual(load_json(work / "outline.json"), plan)

    def test_section_reasoning_is_preserved_ahead_of_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "writing"
            ingest_candidate_run(_make_fake_upstream(Path(tmp)), work)
            plan = _sample_outline_v3()
            note = "几次都是同一人到场。\n等她第一次不能来，再看亲属怎样理解之前的帮忙。"
            units = [dict(purpose="还原分工", development="父母首次请女儿陪诊", sources=["记录一"]),
                     dict(purpose="比较家人回应", development="女儿换班后无法到场", sources=["记录二"])]
            for chapter in plan["chapters"]:
                for section in chapter["sections"]:
                    section.pop("paragraphs", None)
                    section.update(composition_note=note, argument_units=units)
            self.assertEqual(save_outline(work, plan)["errors"], [])
            draft = build_draft_request(work)
            for ch in draft["outline"]["chapters"]:
                for sec in ch["sections"]:
                    self.assertEqual(sec["composition_note"], note)
                    self.assertEqual(sec["argument_units"], units)
                    self.assertNotIn("argument_material", sec)
            md = (work / "细纲.md").read_text("utf8")
            self.assertLess(md.index(note), md.index("父母首次请女儿陪诊"))

    def test_new_units_keep_source_and_method_checks(self):
        plan = _sample_outline_v3()
        method = plan["chapters"][2]["sections"][0]
        method.pop("paragraphs")
        unit = dict(purpose="解释选取依据", development="介绍访谈的开展过程", sources="访谈一")
        method.update(composition_note="从照护发生的地点谈起", argument_units=[unit])
        self.assertIn("sources", str(validate_outline(plan)))
        unit["sources"] = ["访谈一"]
        self.assertEqual(validate_outline(plan), [])
        unit["development"] = "需要明确说明的是，资料覆盖有限。"
        self.assertIn("防御性", str(validate_outline(plan)))

    def test_academic_headings_and_register(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "writing"
            ingest_candidate_run(_make_fake_upstream(Path(tmp)), work)
            plan = _sample_outline_v3()
            for ch in plan["chapters"]:
                for s in ch["sections"]:
                    s.pop("paragraphs", None)
                    s.update(composition_note="先叙述再比较", argument_units=[
                        dict(purpose="比较时间", development="两家人的节奏不同", sources=[])])
            self.assertEqual(save_outline(work, plan)["errors"], [])
            req = build_draft_request(work)
            chapters = req["outline"]["chapters"]
            self.assertEqual(chapters[0]["title"], "问题提出")
            self.assertEqual(chapters[-1]["title"], "结论与讨论")
            self.assertIn("学术书面语", str(req["language_library"]))
            self.assertEqual(chapters[3]["title"], plan["chapters"][3]["title"])
            errors = check_manuscript(work, "# 论文\n## 一、导言\n### 小节\n文字", [])["errors"]
            self.assertIn("问题提出不设小标题", errors)
            self.assertIn("功能章标题应为问题提出", errors)

    def test_quantitative_hypotheses_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            brief = {"route": "quantitative", "propositions_or_hypotheses": ["H1"]}
            (work / "clean_brief.json").write_text(json.dumps(brief), encoding="utf8")
            (work / "outline.json").write_text("{}", encoding="utf8")
            request = build_outline_request(work)
            self.assertNotIn("4", request["structure_library"]["modules"]["framework"]["qualitative_derivation_options"])
            self.assertEqual(request["clean_brief"]["propositions_or_hypotheses"], ["H1"])
            self.assertEqual(build_draft_request(work)["clean_brief"], brief)

    def test_end_to_end_b3_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_fake_upstream(tmp_path)
            work = tmp_path / "run_b3"

            manifest = ingest_candidate_run(src, work)
            self.assertEqual(manifest["route"], "qualitative")
            brief = load_json(work / "clean_brief.json")
            self.assertNotIn("evidence_boundary", brief)

            req = build_outline_request(work, logic_mode=False)
            self.assertEqual(req["stage"], "writing_b3_outline")

            res_outline = save_outline(work, _sample_outline_v3())
            self.assertEqual(res_outline["status"], "passed", res_outline)

            dreq = build_draft_request(work)
            self.assertEqual(dreq["stage"], "writing_b3_draft")

            good_md = """# 既往投入的义务化援引：家庭照护协商中的资源、角色与边界

## 内容提要

本文考察父母过去的资源投入如何成为主张成年子女照护义务的理由。研究采用多案例文本比较方法，围绕跨省陪诊与家庭照护争议展开过程分析。研究提出既往投入的义务化援引概念，顺着概念内在要件推演出投入再界定、角色分合与回应分流三个层次。研究表明，父母既往投入并非自动决定照护分工，而是经过具体互动中的再界定、角色检验与边界调节才形成最终安排。本文细化了代际互惠规范在日常家庭协商中的运作机制与条件边界。

**关键词**：代际互惠；既往投入；照护义务；家庭协商

## 一、问题的提出

在家庭照护分工中，父母过去的资源投入常被亲属用来说明成年子女应当承担的照护责任（王敏，2020）。

## 二、文献综述与分析框架

### （一）代际互惠与孝道伦理的规范解释

代际互惠通常被视为维系家庭养老与照护合作的重要规范基础（王敏，2020）。

### （二）家庭协商与关系工作的互动视角

在日常照护协商中，家庭成员通过关系工作不断界定情感与金钱往来的意义（李华，2022）。

### （三）分析框架：既往投入的义务化援引

紧接上述概念推进，本文将父母既往投入转化为照护义务理由的过程概括为既往投入的义务化援引，并从投入界定、援引角色与义务落地三个内在要件依次推演出后文分析框架（王敏，2020；李华，2022）。

## 三、研究方法与案例资料

本文基于公开家庭照护协商文本开展多案例比较，围绕事件先后序列提取请求、理由与回应过程（公开帖文，2026）。

## 四、投入如何进入议程：异议触发与选择性激活

### （一）从日常沉默到异议后的道德归账

在跨省陪诊争议中，母亲起初并未提起早年支出，直到女儿拒绝全程陪同妹妹就医并建议本地就诊，母亲才翻出教育开支与未来养老（公开帖文，2026）。这一转折说明，常态养育支出平时并不自动成为义务依据，而是在原请求受阻后才被重新界定。

## 五、谁在向谁主张：五重角色分合与道德张力

### （一）跨对象转嫁与同辈问责的对照

当母亲援引对姐姐的教育投入、却要求姐姐跨省照料妹妹时，照护对象与原投入主体发生错位（公开帖文，2026）。这种角色错位显著降低了主张的说服力。

## 六、义务如何落地或受阻：分层回应与替代分流

### （一）承认受益与拒绝指派的边界调节

面对升级后的道德施压，姐姐提出了本地就医的替代方案，同时维持拒绝全程离岗的立场（公开帖文，2026）。由此可见，成年子女将承认亲属联系与接受具体指派分开了。

## 七、结论与讨论

### （一）主要结论与讨论

父母既往投入顺着投入再界定、角色分合与回应分流三个环节进入照护协商，而非机械决定最终分工（王敏，2020；李华，2022）。未来研究可通过面向同一家庭多成员的配对访谈，进一步追踪长期分工演变。
"""
            refs = [
                {"source_id": "A_1111111111111111", "marker": "王敏，2020", "entry": "王敏：《代际互惠与家庭照护分工》，《社会学研究》2020年。"},
                {"source_id": "A_2222222222222222", "marker": "李华，2022", "entry": "李华：《家庭协商中的道德账本与关系工作》，《社会》2022年。"},
                {"source_id": "mat_case_01", "marker": "公开帖文，2026", "entry": "公开帖文：《跨省陪诊争议家庭记录》，2026年3月1日。"},
            ]
            dres = save_draft(work, good_md, refs)
            self.assertEqual(dres["status"], "passed", dres)
            self.assertEqual(len(dres["distribution"]), 7)

            treport = typeset_work_dir(work)
            self.assertEqual(treport["status"], "passed", treport)

    def test_b3_gates_block_mismatch_defensive_method_and_enumeration(self):
        # 1. Framework layers vs empirical chapters mismatch blocked
        bad_map = _sample_outline_v3()
        bad_map["chapters"] = [ch for i, ch in enumerate(bad_map["chapters"]) if i != 5]
        errs1 = validate_outline(bad_map, route="qualitative")
        self.assertTrue(any("一一对应" in e for e in errs1), errs1)

        # 2. Method section with 研究边界 or defensive wording blocked in outline
        bad_method = _sample_outline_v3()
        bad_method["chapters"][2]["sections"].append({
            "title": "资料特征与研究边界",
            "paragraphs": ["需要明确说明的是，资料覆盖有限，本文严格立足于可见分工安排。"],
        })
        errs2 = validate_outline(bad_method, route="qualitative")
        self.assertTrue(any("研究边界" in e for e in errs2), errs2)
        self.assertTrue(any("防御性免责" in e for e in errs2), errs2)

        # 3. Draft checks block soft defensive disclaimers in method AND parallel enumeration in analysis
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_fake_upstream(tmp_path)
            work = tmp_path / "run_b3"
            ingest_candidate_run(src, work)
            save_outline(work, _sample_outline_v3())
            bad_md = """# 测试稿

## 内容提要

本文考察照护义务。

**关键词**：代际；照护

## 一、问题的提出

引言正文（王敏，2020）。

## 三、研究方法与案例资料

### （一）资料来源特征与研究边界

需要明确说明的是，网络自述覆盖有限，因此本文全部经验分析均严格立足于公开文本记录的可见分工安排（公开帖文，2026）。

## 四、投入如何进入议程：异议触发与选择性激活

### （一）分析节

第一条路径是异议后归账（公开帖文，2026）。

第二条路径是房产前置问责（公开帖文，2026）。

第一层分析逻辑直接从概念的前半段推演而来，答案立刻清晰起来（王敏，2020）。
"""
            refs = [
                {"source_id": "A_1111111111111111", "marker": "王敏，2020", "entry": "王敏：《代际互惠》，《社会学研究》2020年。"},
                {"source_id": "mat_case_01", "marker": "公开帖文，2026", "entry": "公开帖文：《家庭记录》，2026年。"},
            ]
            report = check_manuscript(work, bad_md, refs)
            self.assertEqual(report["status"], "needs_revision")
            self.assertTrue(any("研究边界" in e for e in report["errors"]), report["errors"])
            self.assertTrue(any("需要明确说明的是" in e for e in report["errors"]), report["errors"])
            self.assertTrue(any("覆盖有限" in e for e in report["errors"]), report["errors"])
            self.assertTrue(any("严格立足于" in e for e in report["errors"]), report["errors"])
            self.assertTrue(any("可见分工" in e for e in report["errors"]), report["errors"])
            self.assertTrue(any("分点贴标签罗列" in e for e in report["errors"]), report["errors"])
            self.assertTrue(any("元话语或讲课式口语过渡" in e for e in report["errors"]), report["errors"])

    def test_start_from_topic_direct_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = _make_fake_upstream(tmp_path)
            work = tmp_path / "writing_out"
            started = start_from_topic(src, work_dir=work, target_words=16000)
            self.assertEqual(started["status"], "outline_ready")
            self.assertEqual(started["pipeline"], "v016_writing_b3")
            self.assertTrue((work / "clean_brief.json").is_file())
            self.assertTrue((work / "outline_request.json").is_file())
            # Upstream directory stays untouched
            self.assertFalse((src / "outline_request.json").exists())
            st = inspect_status(work)
            self.assertEqual(st["status"], "outline_ready")


if __name__ == "__main__":
    unittest.main()
