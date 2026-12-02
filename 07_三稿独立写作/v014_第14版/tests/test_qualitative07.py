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


def review_fixture(folder, subject, decision='accepted', thread='fixture-review'):
    folder.mkdir(parents=True, exist_ok=True)
    result = {'content_sha256': subject['content_sha256'], 'decision': decision,
              'assessment': 'fixture only', 'checks': {k: {'status': 'pass', 'reason': 'fixture'} for k in qual.REVIEW_CHECKS},
              'issues': [] if decision == 'accepted' else [{'location': '摘要', 'reason': 'fixture', 'action': 'revise'}]}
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
        task["reviewed_writing_plan"] = {"plan_contract": "progressive_v2"}
        for index, chapter in enumerate(task["sections"], 1):
            old = f"{'一二三四五六'[index - 1]}、{chapter['section']}"
            new = f"{index}、{chapter['section']}"
            chapter.update(subsections=[{"title": "分节"}], matrix_results=index >= 5,
                           dimension_ids=["D1"] if index == 5 else [])
            draft["manuscript"] = draft["manuscript"].replace(f"## {old}\n", f"## {new}\n### 分节\n")
            for claim in draft["claims"]:
                if claim["section"] == old:
                    claim["section"] = new
        calls = []

        def provider(role, request, folder):
            calls.append(request)
            ident = f"synthetic-{len(calls)}"
            if role == "review":
                return review_fixture(folder, request, thread=ident)
            if request.get("chapter_only"):
                number = request["chapter_number"]
                self.assertEqual(len(request["prior_chapters"]), number - 1)
                heading = f"{number}、{request['chapter_only']['section']}"
                body = draft["manuscript"].split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
                manuscript = f"## {heading}{body.rstrip()}\n\n保存章节 {number}。"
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

        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder) / "run"
            result = qual.run_loop(task, work, provider, context=task)
            self.assertEqual(result["status"], "passed", result)
            qual.publish_current(work)
            exported = Path(qual.export_delivery(work)["files"]["manuscript.md"]).read_text(encoding="utf-8")
            self.assertEqual(exported.count("保存章节"), len(task["sections"]))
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
