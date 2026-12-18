"""Synthetic contract tests only; no research or model execution."""
import copy
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
from test_stage07 import stage07
from runtime import value_hash
import qualitative07 as qual


def fixture():
    names = ['问题的提出', '文献回顾', '理论分析框架', '资料与方法', '经验发现', '讨论与结论']
    row = {'dimension_id': 'D1', 'status': 'tentative',
           'evidence': [{'material_id': 'M1', 'relation': 'support'}]}
    task = {'input_files': [], 'sections': [{'section': n} for n in names],
            'materials': [{'material_id': 'M1'}], 'literature': {'rows': []}, 'theories': [],
            'matrix': {'rows': [row]}, 'findings': [row]}
    headings = [f'{i}、{n}' for i, n in zip('一二三四五六', names)]
    sentence = '规则文本显示条件差异（材料一）。'
    text = '# 制度规则比较\n\n## 摘要\n' + sentence + '\n关键词：规则；条件；组织；比较\n'
    text += ''.join(f'\n## {h}\n{sentence}\n' for h in headings)
    text += '\n## 参考文献\n材料一：公开规则。\n'
    draft = {'pack_id': value_hash(task), 'authorship': 'fixture', 'manuscript': text,
             'references': [{'source_id': 'M1', 'marker': '（材料一）', 'entry': '材料一：公开规则。'}],
             'claims': [{'claim_id': str(i), 'section': h, 'text': sentence,
                         'claim_type': 'result', 'scope_limit': '书面规则', 'source_ids': ['M1'],
                         'dimension_id': 'D1'} for i, h in enumerate(['摘要', headings[4], headings[5]])]}
    return task, draft


class IntakeTest(unittest.TestCase):
    def test_structural_and_empirical_intake(self):
        task, draft = fixture()
        result = qual.receive(task, draft)
        self.assertEqual(result['status'], 'needs_review', result['errors'])

    def test_reject_wrong_dimension_and_forged_source(self):
        task, draft = fixture()
        altered = copy.deepcopy(draft)
        altered['claims'][0]['dimension_id'] = 'unknown'
        altered['claims'][1]['source_ids'] = ['unknown']
        self.assertEqual(qual.receive(task, altered)['status'], 'needs_revision')

    def test_progressive_intake_accepts_split_paragraphs_and_rejects_wrong_chapter(self):
        task, draft = fixture()
        task["progressive_structure"] = True
        for index, chapter in enumerate(task["sections"], 1):
            old, new = f"{'一二三四五六'[index - 1]}、{chapter['section']}", f"{index}、{chapter['section']}"
            chapter.update(subsections=[{"title": "分节"}], matrix_results=index >= 5,
                           dimension_ids=["D1"] if index == 5 else [])
            draft["manuscript"] = draft["manuscript"].replace(f"## {old}\n", f"## {new}\n### 分节\n")
            for claim in draft["claims"]:
                if claim["section"] == old:
                    claim["section"] = new
        draft["pack_id"] = value_hash(task)
        draft["manuscript"] = draft["manuscript"].replace("### 分节\n", "### 分节\n\n独立段落。\n\n")
        self.assertEqual(qual.receive(task, draft)["status"], "needs_review")
        task["matrix"]["rows"].append(dict(task["matrix"]["rows"][0], dimension_id="D2"))
        task["sections"][4]["dimension_ids"].append("D2")
        draft["claims"].append(dict(draft["claims"][0], claim_id="summary-D2", dimension_id="D2"))
        draft["pack_id"] = value_hash(task)
        self.assertTrue(any("未覆盖分配的经验维度：D2" in error for error in qual.receive(task, draft)["errors"]))
        task["matrix"]["rows"][-1]["status"] = "unresolved"
        draft["claims"].pop()
        draft["pack_id"] = value_hash(task)
        self.assertEqual(qual.receive(task, draft)["status"], "needs_review")
        task["sections"][4]["dimension_ids"] = ["D2"]
        draft["pack_id"] = value_hash(task)
        self.assertTrue(any("未分配" in error for error in qual.receive(task, draft)["errors"]))
        draft["manuscript"] = draft["manuscript"].replace("### 分节", "### 偏离任务", 1)
        self.assertTrue(any("分节" in error for error in qual.receive(task, draft)["errors"]))

    def test_reject_missing_section_and_wrong_pack(self):
        task, draft = fixture()
        draft['pack_id'] = 'wrong'
        draft['manuscript'] = draft['manuscript'].replace('## 五、经验发现', '## 删除')
        self.assertEqual(qual.receive(task, draft)['status'], 'needs_revision')


def review_fixture(folder, subject, decision='accepted', thread='fixture-review', location='摘要'):
    folder.mkdir(parents=True, exist_ok=True)
    result = {'content_sha256': subject['content_sha256'], 'decision': decision,
              'assessment': 'fixture only', 'checks': {k: {'status': 'pass', 'reason': 'fixture'} for k in qual.REVIEW_CHECKS},
              'issues': [] if decision == 'accepted' else [{'location': location, 'reason': 'fixture', 'action': 'revise'}]}
    (folder / 'response.json').write_text(json.dumps(result), encoding='utf-8')
    (folder / 'login_status.json').write_text('{"chatgpt": true}', encoding='utf-8')
    (folder / 'prompt.txt').write_text(subject['content_sha256'], encoding='utf-8')
    (folder / 'events.jsonl').write_text('\n'.join(map(json.dumps, [{'type': 'thread.started', 'thread_id': thread},
                                    {'type': 'turn.completed'}])), encoding='utf-8')
    return result, qual.native_receipt(folder)


class ReviewTest(unittest.TestCase):
    def test_independent_review_and_reject_reused_or_tampered_receipt(self):
        task, draft = fixture()
        intake = qual.receive(task, draft)
        with tempfile.TemporaryDirectory() as folder:
            response, receipt = review_fixture(Path(folder), intake)
            self.assertEqual(qual.independent_review(intake, response, receipt, set())['decision'], 'accepted')
            with self.assertRaises(ValueError):
                qual.independent_review(intake, response, receipt, {'fixture-review'})
            response['assessment'] = 'changed'
            with self.assertRaises(ValueError):
                qual.independent_review(intake, response, receipt, set())


class LoopTest(unittest.TestCase):
    def test_review_revision_and_fresh_recheck(self):
        task, draft = fixture()
        calls = []
        def provider(role, request, folder):
            calls.append((role, request))
            ident = f'fixture-{len(calls)}'
            if role == 'review':
                return review_fixture(folder, request, 'revise' if len(calls) == 2 else 'accepted', ident)
            folder.mkdir(parents=True)
            response = copy.deepcopy(draft)
            if request['revision_requirements']:
                response['manuscript'] = response['manuscript'].replace('制度规则比较', '制度规则与条件比较')
            (folder / 'response.json').write_text(json.dumps(response), encoding='utf-8')
            (folder / 'login_status.json').write_text('{"chatgpt": true}', encoding='utf-8')
            (folder / 'prompt.txt').write_text('fixture only', encoding='utf-8')
            (folder / 'events.jsonl').write_text('\n'.join(map(json.dumps, [{'type': 'thread.started', 'thread_id': ident},
                                                 {'type': 'turn.completed'}])), encoding='utf-8')
            return response, qual.native_receipt(folder)
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder) / 'run'
            result = qual.run_loop(task, work, provider, context=task)
            self.assertEqual(result['status'], 'passed', result)
            self.assertEqual([r['review'] for r in result['history']], ['revise', 'accepted'])
            self.assertIn('independent_review', calls[2][1]['revision_requirements'])
            self.assertNotEqual(result['history'][0]['review_invocation'], result['history'][1]['review_invocation'])
            qual.publish_current(work)
            self.assertEqual(qual.validate_delivery(work)['status'], 'passed')
            final = Path(qual.export_delivery(work)['files']['manuscript.md'])
            with patch.object(stage07, 'ROOT', Path(folder)):
                self.assertEqual(stage07.validate(work)['status'], 'passed')
                self.assertEqual(stage07.export(work)['files']['manuscript.md'], str(final))
            self.assertIn('制度规则与条件比较', final.read_text(encoding='utf-8'))
            final.write_text('tampered', encoding='utf-8')
            with self.assertRaises(ValueError):
                qual.export_delivery(work)

    def test_progressive_run_preserves_chapter_prose_and_requires_all_receipts(self):
        task, draft = fixture()
        task["progressive_structure"] = True
        task["reviewed_writing_plan"] = {"plan_contract": "progressive_v2",
                                          "answer_strategy": "逐步比较", "core_readings": {}}
        for index, chapter in enumerate(task["sections"], 1):
            old = f"{'一二三四五六'[index - 1]}、{chapter['section']}"
            new = f"{index}、{chapter['section']}"
            chapter.update(id=f"section_{index}", bridge="衔接",
                           subsections=[{"title": "分节", "source_ids": []}], matrix_results=index >= 5,
                           dimension_ids=["D1"] if index == 5 else [])
            draft["manuscript"] = draft["manuscript"].replace(f"## {old}\n", f"## {new}\n### 分节\n")
            for claim in draft["claims"]:
                if claim["section"] == old:
                    claim["section"] = new
        calls = []
        task["writing_budget"] = {"revisions": 1}

        def provider(role, request, folder):
            calls.append(request)
            ident = f"synthetic-{len(calls)}"
            if role == "review":
                if folder.parent.name == "attempt_001":
                    return review_fixture(folder, request, decision="revise", thread=ident,
                                          location=f"1、{task['sections'][0]['section']}")
                return review_fixture(folder, request, thread=ident)
            if request.get("chapter_only"):
                number = request["chapter_number"]
                self.assertEqual(request["context_version"], "chapter_v1")
                self.assertEqual(len(request["prior_chapters"]), number - 1)
                self.assertTrue(all("draft" not in item for item in request["prior_chapters"]))
                self.assertNotIn("literature", request["task"])
                heading = f"{number}、{request['chapter_only']['section']}"
                body = draft["manuscript"].split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
                manuscript = f"## {heading}{body.rstrip()}\n\n保存章节 {number}。"
            elif request.get("section_revision"):
                self.assertEqual(len(request["section_revision"]), 1)
                self.assertNotIn("previous_draft", request)
                item = request["section_revision"][0]
                heading = item["heading"]
                manuscript = "## " + heading + "\n" + item["body"].rstrip() + "\n局部返修。"
            else:
                self.assertTrue(request["abstract_only"])
                self.assertEqual(len(request["chapter_drafts"]), len(task["sections"]))
                heading = "摘要"
                manuscript = draft["manuscript"].split("\n## 1、", 1)[0]
            claims = [claim for claim in draft["claims"] if claim["section"] == heading]
            response = dict(draft, pack_id=value_hash(task), manuscript=manuscript,
                            claims=claims, references=draft["references"] if claims else [])
            folder.mkdir(parents=True)
            qual.write(folder / "response.json", response)
            qual.write(folder / "login_status.json", {"chatgpt": True})
            (folder / "prompt.txt").write_text("synthetic", encoding="utf-8")
            events = [{"type": "thread.started", "thread_id": ident}, {"type": "turn.completed"}]
            (folder / "events.jsonl").write_text("\n".join(map(json.dumps, events)), encoding="utf-8")
            return response, qual.native_receipt(folder)

        context = dict(task, source_catalog=qual.catalog(task), pack_id=value_hash(task))
        with tempfile.TemporaryDirectory() as folder, patch.object(qual, "author_context", return_value=context):
            work = Path(folder) / "run"
            result = qual.run_loop(task, work, provider, context=context)
            self.assertEqual(result["status"], "passed", result)
            qual.publish_current(work)
            exported = Path(qual.export_delivery(work)["files"]["manuscript.md"]).read_text(encoding="utf-8")
            self.assertEqual(exported.count("保存章节"), len(task["sections"]))
            self.assertEqual(exported.count("局部返修。"), 1)
            with patch.object(stage07, "ROOT", Path(folder)):
                word = Path(stage07.export(work)["files"]["manuscript.docx"])
            from zipfile import ZipFile
            with ZipFile(word) as package:
                self.assertIn("局部返修。", package.read("word/document.xml").decode("utf-8"))
            delta = qual.load(work / "attempt_002/revision_delta.json")
            self.assertEqual(delta["sections"], [f"1、{task['sections'][0]['section']}"])
            gate = work / "qualitative_gate.json"
            report = qual.load(gate)
            del report["history"][0]["chapter_invocations"]
            qual.write(gate, report)
            qual.publish_current(work)
            with self.assertRaisesRegex(ValueError, "Missing saved chapter"):
                qual.export_delivery(work)

    def test_exhausted_machine_revision_cannot_export(self):
        task, draft = fixture()
        task['writing_budget'] = {'revisions': 1}
        calls = []
        def provider(role, request, folder):
            calls.append(role)
            self.assertEqual(role, 'draft')
            folder.mkdir(parents=True)
            (folder / 'response.json').write_text(json.dumps(draft), encoding='utf-8')
            (folder / 'login_status.json').write_text('{"chatgpt": true}', encoding='utf-8')
            (folder / 'prompt.txt').write_text('fixture only', encoding='utf-8')
            (folder / 'events.jsonl').write_text('\n'.join(map(json.dumps, [{'type': 'thread.started', 'thread_id': str(len(calls))},
                                                 {'type': 'turn.completed'}])), encoding='utf-8')
            return draft, qual.native_receipt(folder)
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder) / 'run'
            result = qual.run_loop(task, work, provider, context=task)
            self.assertEqual(result['status'], 'needs_revision')
            self.assertEqual(calls, ['draft', 'draft'])
            qual.publish_current(work)
            self.assertEqual(qual.validate_delivery(work)['status'], 'needs_revision')
            with self.assertRaises(ValueError):
                qual.export_delivery(work)


class V3OutlineAndAbstractContractTest(unittest.TestCase):
    def test_v3_chapter_and_scoped_revision_preserve_outline_without_internal_ids(self):
        task, draft = fixture()
        task["progressive_structure"] = True
        task["research_question"] = "小区去包干制后为何分化？"
        task["writing_requirements"] = (
            "# 学术写作原则 v3\n\n## 全文\n直接论证。\n\n## 引文与综述\n内容领句。\n\n## 理论与分析\n展开解释。\n\n## 摘要\n连贯概括。"
        )
        task["literature"] = {"rows": [{
            "article_id": "A_d79f443b0df17aff3f6704db",
            "authors": ["张磊"],
            "year": "2005",
            "title": "业主维权运动",
            "journal": "社会学研究",
            "abstract_summary": "利益集团侵害与业主维权。",
            "url": "https://example.com/hidden",
            "abstract_hash": "deadbeef",
            "provenance": [{"observation_id": "batch_001:1"}],
        }]}
        lit_chapter = {
            "id": "literature_framework",
            "title": "文献综述与分析框架",
            "section": "文献综述与分析框架",
            "functions": ["literature", "framework"],
            "dimension_ids": [],
            "matrix_results": False,
            "contribution": "整合三条路径并推导D1–D4框架。",
            "question": "三条路径如何递进？",
            "argument": "内外割裂需要通过D1与D2交互弥合。",
            "bridge": "下章进入比较设计。",
            "subsections": [{
                "title": "产权激励与社区政体",
                "question": "业主为何维权？",
                "argument": "产权受损推动动员。",
                "bridge": "转向内部信任。",
                "paragraphs": ["单元一：剖析D1（透明悖论）与材料246fb282bc7b8911的边界。"],
                "source_ids": ["A_d79f443b0df17aff3f6704db"],
            }],
        }
        task["sections"] = [lit_chapter]
        task["reviewed_writing_plan"] = {
            "plan_contract": "progressive_v2",
            "answer_strategy": "全文围绕D1–D4与主问题推进，合并D1与D2分析突破期。",
            "framework": {
                "core_concept": "双维交互",
                "gap": "内外割裂",
                "deduction": "由D1（财权隔离）推演信任。",
                "dimensions": [{"id": "D1"}],
            },
            "review_paths": [{
                "question": "路径一问题",
                "explanation": "路径一解释",
                "open_question": "未解问题",
                "source_ids": ["A_d79f443b0df17aff3f6704db"],
                "argument_units": [{
                    "claim": "产权受损驱动动员",
                    "relation": "起点",
                    "new_understanding": "非抽象觉醒",
                    "source_ids": ["A_d79f443b0df17aff3f6704db"],
                }],
            }],
            "review_synthesis": "综合三条路径并回应D3失灵边界。",
            "core_readings": {
                "A_d79f443b0df17aff3f6704db": {
                    "question": "为何爆发？",
                    "explanation": "分利联盟",
                    "finding": "北京六小区个案",
                    "conditions": "初期维权",
                    "boundary": "未及日常治理",
                    "claims": [{"claim": "结构性侵权驱动维权。", "locator": "正文第223页", "requires_fulltext": False}],
                }
            },
        }
        ctx = dict(task, pack_id=value_hash(task), source_catalog=qual.catalog(task))
        req = qual.chapter_request(ctx, lit_chapter, 2, [])
        self.assertEqual(req["chapter_only"]["heading"], "2、文献综述与分析框架")
        self.assertIn("answer_strategy", req["task"])
        self.assertIn("review_paths", req["task"])
        self.assertIn("review_synthesis", req["task"])
        self.assertIn("framework", req["task"])
        self.assertIn("paragraphs", req["chapter_only"]["subsections"][0])
        self.assertEqual(
            req["task"]["core_readings"]["A_d79f443b0df17aff3f6704db"]["claims"][0]["locator"],
            "正文第223页",
        )
        src = req["task"]["source_catalog"]["A_d79f443b0df17aff3f6704db"]
        self.assertNotIn("provenance", src)
        self.assertNotIn("url", src)
        serialized_prose = json.dumps({
            "answer_strategy": req["task"]["answer_strategy"],
            "review_synthesis": req["task"]["review_synthesis"],
            "chapter": req["chapter_only"],
        }, ensure_ascii=False)
        self.assertNotRegex(serialized_prose, r"D[1-4]")
        self.assertNotIn("246fb282bc7b8911", serialized_prose)

        prev = dict(draft, pack_id=ctx["pack_id"], manuscript="# 标题\n\n## 摘要\n摘要。\n关键词：甲；乙；丙；丁\n\n## 1、文献综述与分析框架\n旧正文。\n\n## 参考文献\n条目。\n")
        scoped = qual.scoped_revision_request(
            ctx, prev, {"independent_review": [{"location": "1、文献综述与分析框架", "reason": "深化", "action": "补论证"}]}
        )
        self.assertIsNotNone(scoped)
        self.assertIn("answer_strategy", scoped["task"])
        self.assertEqual(scoped["task"]["research_question"], task["research_question"])
        self.assertIn("review_paths", scoped["section_revision"][0]["writing_context"]["task"])

    def test_abstract_chapters_request_strips_internal_metadata(self):
        ctx = {
            "pack_id": "pack123",
            "research_question": "核心问题",
            "writing_requirements": "# 学术写作原则 v3\n\n## 全文\n正文。\n\n## 摘要\n摘要要求。",
        }
        chapter_drafts = [{
            "chapter": "引言",
            "invocation_id": "inv-001",
            "draft": {
                "manuscript": "## 1、引言\n正文内容。",
                "references": [{"source_id": "246fb282bc7b8911", "marker": "（材料一）", "entry": "条目"}],
                "claims": [{"claim_id": "C1", "dimension_id": "D1", "source_ids": ["246fb282bc7b8911"]}],
            },
        }]
        req = qual.abstract_chapters_request(ctx, chapter_drafts)
        self.assertTrue(req["abstract_only"])
        self.assertEqual(len(req["chapter_drafts"]), 1)
        self.assertEqual(req["chapter_drafts"][0], {"chapter": "引言", "manuscript": "## 1、引言\n正文内容。"})
        self.assertNotIn("246fb282bc7b8911", json.dumps(req, ensure_ascii=False))
        self.assertIn("关键词：", qual.model_instruction("draft", req))
        self.assertIn("300—450字", qual.model_instruction("draft", req))

    def test_abstract_background_provenance_vs_body_inline_citation_rules(self):
        task, draft = fixture()
        # Abstract removes inline citation marker while keeping matrix/source background provenance
        draft["manuscript"] = draft["manuscript"].replace(
            "## 摘要\n规则文本显示条件差异（材料一）。\n",
            "## 摘要\n规则文本显示条件差异。\n",
        )
        draft["claims"][0]["text"] = "规则文本显示条件差异。"
        result = qual.receive(task, draft)
        self.assertEqual(result["status"], "needs_review", result["errors"])

        # Body chapter missing inline citation marker must still be rejected
        bad_body = copy.deepcopy(draft)
        bad_body["manuscript"] = bad_body["manuscript"].replace(
            "## 五、经验发现\n规则文本显示条件差异（材料一）。\n",
            "## 五、经验发现\n规则文本显示条件差异。\n",
        )
        bad_body["claims"][1]["text"] = "规则文本显示条件差异。"
        body_result = qual.receive(task, bad_body)
        self.assertEqual(body_result["status"], "needs_revision")
        self.assertTrue(any("引文标记与来源不对应" in err for err in body_result["errors"]))

    def test_narrative_citation_matching_vs_real_miscitation(self):
        from manuscript07 import citation_marker_matches

        # Parenthetical and equivalent author(year) narrative forms pass
        self.assertTrue(citation_marker_matches("Shapiro，1987", "信任制度化依赖代理监督（Shapiro，1987）。"))
        self.assertTrue(citation_marker_matches("Shapiro，1987", "Shapiro（1987）指出非人格信任需要第三方机制。"))
        self.assertTrue(citation_marker_matches("陈鹏，2016", "陈鹏（2016）提出公民维权的阶梯逻辑。"))
        self.assertTrue(citation_marker_matches("Espeland & Sauder，2007", "Espeland和Sauder（2007）分析了排名反应性。"))
        self.assertTrue(citation_marker_matches("Marwell等，2020", "Marwell等（2020）区分了项目化与治理网络。"))
        self.assertTrue(citation_marker_matches("Ostrom，1990", "Ostrom（1990：25）讨论了自主治理的边界。"))
        self.assertTrue(citation_marker_matches("Ostrom，1990：25", "Ostrom（1990：25）讨论了自主治理的边界。"))
        self.assertTrue(citation_marker_matches("（Gouldner，1960）", "Gouldner（1960）区分了交换与互惠规范。"))
        self.assertTrue(citation_marker_matches("（许琪，2013）", "已有研究呈现了合作型同住（许琪，2013；陶涛等，2022）。"))
        self.assertTrue(citation_marker_matches("（唐灿等，2009）", "家产被用来主张赡养责任（唐灿等，2009，第31页）。"))

        # Real miscitations (wrong year, wrong author, missing year/author, wrong page) are rejected
        self.assertFalse(citation_marker_matches("Shapiro，1987", "Shapiro（1988）指出非人格信任需要第三方机制。"))
        self.assertFalse(citation_marker_matches("Shapiro，1987", "Weber（1987）指出非人格信任需要第三方机制。"))
        self.assertFalse(citation_marker_matches("Shapiro，1987", "Shapiro指出非人格信任需要第三方机制。"))
        self.assertFalse(citation_marker_matches("Shapiro，1987", "研究（1987）指出非人格信任需要第三方机制。"))
        self.assertFalse(citation_marker_matches("Ostrom，1990：25", "Ostrom（1990：30）讨论了自主治理的边界。"))

        # End-to-end receive() check with narrative citation vs wrong year
        task, draft = fixture()
        draft["references"][0]["marker"] = "陈鹏，2016"
        draft["manuscript"] = draft["manuscript"].replace("（材料一）", "，见陈鹏（2016）")
        for claim in draft["claims"]:
            claim["text"] = claim["text"].replace("（材料一）", "，见陈鹏（2016）")
        ok = qual.receive(task, draft)
        self.assertEqual(ok["status"], "needs_review", ok["errors"])

        wrong = copy.deepcopy(draft)
        wrong["manuscript"] = wrong["manuscript"].replace("陈鹏（2016）", "陈鹏（2017）")
        for claim in wrong["claims"]:
            claim["text"] = claim["text"].replace("陈鹏（2016）", "陈鹏（2017）")
        bad = qual.receive(task, wrong)
        self.assertEqual(bad["status"], "needs_revision")
        self.assertTrue(any("引文标记与来源不对应" in err for err in bad["errors"]))

    def test_v3_full_rewrite_and_scoped_merge_preserve_narrative_refs(self):
        task, draft = fixture()
        task["writing_requirements"] = (
            "# 学术写作原则 v3\n\n## 全文\n直接展开判断。\n\n"
            "## 引文与综述\n普通文献以内容领句。\n\n## 摘要\n300—450字。\n"
        )
        task["progressive_structure"] = True
        task["sections"] = [
            {
                "id": "analysis",
                "title": "经验发现",
                "section": "经验发现",
                "functions": ["analysis"],
                "dimension_ids": ["D1"],
                "matrix_results": True,
                "task": "结合 D1 说明机制",
                "bridge": "承接前章",
                "development_tasks": ["核查 D1 与 M1 的边界"],
                "subsections": [{"title": "机制分析", "source_ids": ["M1"], "paragraphs": ["围绕 D1 展开"]}],
            },
        ]
        task["research_findings"] = [{
            "explanation": "D1 维度下 M1 显示显著差异。",
            "bindings": [{"dimension_id": "D1", "material_ids": ["M1"]}],
        }]
        task["reviewed_writing_plan"] = {
            "plan_contract": "progressive_v2",
            "answer_strategy": "围绕 D1 展开解释。",
            "framework": {"core_concept": "规则条件", "deduction": "由 D1 推导命题"},
            "core_readings": {"M1": {"finding": "发现", "claims": [{"claim": "原论断", "locator": "p.12"}]}},
            "review_paths": [],
            "review_synthesis": "",
        }
        ctx = qual.author_context(task)
        ctx["language_texts"] = {"guide": "旧语言手册不应覆盖 v3"}

        # 1. Empirical chapter request cleans research_findings explanation & development_tasks and drops language_texts
        ch_req = qual.chapter_request(ctx, task["sections"][0], 1, [])
        self.assertNotIn("language_texts", ch_req["task"])
        self.assertNotIn("D1", ch_req["task"]["research_findings"][0]["explanation"])
        self.assertEqual(ch_req["task"]["research_findings"][0]["bindings"][0]["dimension_id"], "D1")
        self.assertNotIn("D1", ch_req["chapter_only"]["development_tasks"][0])

        # 2. Full rewrite request produces streamlined full_v1 payload
        prev = {
            "pack_id": ctx["pack_id"],
            "manuscript": "# 题名\n\n## 摘要\n摘要。\n\n## 1、经验发现\n### 机制分析\n陈鹏（2016）提出分析。\n\n## 参考文献\n陈鹏，2016，《条目》。\n",
            "references": [{"source_id": "M1", "marker": "陈鹏，2016", "entry": "陈鹏，2016，《条目》。"}],
            "claims": [{"claim_id": "C0001", "section": "1、经验发现", "text": "陈鹏（2016）提出分析。",
                        "claim_type": "result", "scope_limit": "界限", "source_ids": ["M1"], "dimension_id": "D1"}],
        }
        full_req = qual.full_rewrite_request(ctx, prev, {"machine_errors": ["修正"]})
        self.assertEqual(full_req["context_version"], "full_v1")
        self.assertNotIn("language_texts", full_req["task"])
        self.assertNotIn("D1", full_req["task"]["answer_strategy"])
        self.assertEqual(full_req["task"]["core_readings"]["M1"]["claims"][0]["locator"], "p.12")

        # 3. Scoped revision drops language_texts and merge preserves narrative-only citations
        scoped = qual.scoped_revision_request(
            ctx, prev, {"independent_review": [{"location": "1、经验发现", "reason": "深化", "action": "补细节"}]}
        )
        self.assertNotIn("language_texts", scoped["task"])
        self.assertIn("chapter_sequence", scoped["task"])
        revised = {
            "pack_id": ctx["pack_id"],
            "manuscript": "## 1、经验发现\n### 机制分析\n陈鹏（2016）进一步细化了边界。\n",
            "references": [{"source_id": "M1", "marker": "陈鹏，2016", "entry": "陈鹏，2016，《条目》。"}],
            "claims": [],
        }
        merged = qual.merge_scoped_revision(prev, revised, scoped)
        self.assertEqual([r["source_id"] for r in merged["references"]], ["M1"])

        # 4. prior_chapters carries entry; assemble_chapters allows same source_id+marker entry punctuation diffs
        #    while strictly rejecting conflicting markers
        ch_req_with_prior = qual.chapter_request(
            ctx, task["sections"][0], 1, [{"chapter": "前章", "draft": prev}]
        )
        self.assertEqual(ch_req_with_prior["prior_chapters"][0]["references"][0]["entry"], "陈鹏，2016，《条目》。")

        abs_resp = {
            "pack_id": ctx["pack_id"],
            "authorship": "test",
            "manuscript": "# 题名\n\n## 摘要\n摘要内容。\n\n关键词：甲；乙；丙；丁\n",
            "references": [],
            "claims": [],
        }
        ch1 = {
            "pack_id": ctx["pack_id"],
            "manuscript": "## 1、经验发现\n### 机制分析\n陈鹏（2016）提出分析。\n",
            "references": [{"source_id": "M1", "marker": "陈鹏，2016", "entry": "陈鹏，2016，《条目》：1–10。"}],
            "claims": [],
        }
        # Same source_id + same marker with slight entry diff merges cleanly in merge_scoped_revision
        revised_entry_diff = dict(
            revised,
            references=[{"source_id": "M1", "marker": "陈鹏，2016", "entry": "陈鹏，2016，《条目》，1–10。"}],
        )
        merged2 = qual.merge_scoped_revision(prev, revised_entry_diff, scoped)
        self.assertEqual(merged2["references"][0]["entry"], "陈鹏，2016，《条目》。")
        # Different marker for same source_id is strictly rejected
        bad_marker = dict(
            revised,
            references=[{"source_id": "M1", "marker": "陈鹏，2017", "entry": "陈鹏，2016，《条目》。"}],
        )
        with self.assertRaisesRegex(ValueError, "shared citation definition"):
            qual.merge_scoped_revision(prev, bad_marker, scoped)
        assembled = qual.assemble_chapters(task, abs_resp, [ch1])
        self.assertIn("陈鹏，2016，《条目》：1–10。", assembled["manuscript"])
