from pathlib import Path
import sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import voice_b
import typeset_b
from ingest import write_json
from pipeline_b import build_parser,inspect_status

ORIGINAL = '# 论文\n\n## 内容提要\n\n概要。\n\n**关键词**：研究\n\n## 一、问题提出\n\n2020年，“原话”（陈某，2020，第3页）。系数 -0.17。\n\n| 项 | 值 |\n|:--|:--|\n| x | -0.17 |\n'
CHECK={'status':'passed','errors':[],'stats':{'body_chars':15000}}


class VoiceEditTest(unittest.TestCase):
    def test_protected_data_and_paragraphs(self):
        self.assertEqual(voice_b.differences(ORIGINAL,ORIGINAL.replace('。系数','。\n\n系数')),[])
        for old,new,field in [('原话','换词','quotes'),('第3页','第4页','citations'),
                              ('-0.17','0.17','numbers'),('问题提出','引论','headings'),
                              ('| x |','| y |','table_or_formula')]:
            with self.subTest(field=field):
                self.assertIn(field,{v['field'] for v in voice_b.differences(ORIGINAL,ORIGINAL.replace(old,new))})

    def test_external_receipt_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            (work/'manuscript.md').write_text(ORIGINAL,encoding='utf8')
            write_json(work/'references.json',[])
            write_json(work/'draft_check.json',CHECK)
            self.assertEqual(voice_b.export_source(work).name,'manuscript.md')
            voice_b.configure(work,True)
            self.assertEqual(inspect_status(work)['status'],'voice_pending')
            with self.assertRaises(ValueError): voice_b.export_source(work)
            req=voice_b.prepare(work)
            self.assertFalse(req['reusable'])
            self.assertEqual(set(voice_b.request(work)['payload']),{'manuscript'})
            with patch.object(voice_b,'check_manuscript',return_value=CHECK):
                self.assertEqual(voice_b.receive(work,ORIGINAL.replace('原话','错'),req['request_id'])['status'],'needs_recovery')
                self.assertEqual(voice_b.receive(work,ORIGINAL,req['request_id'])['status'],'passed')
            self.assertTrue(voice_b.prepare(work)['reusable'])
            self.assertEqual(voice_b.run_native(work)['reused'],True)
            self.assertEqual(voice_b.export_source(work).name,'manuscript.revised.md')
            self.assertEqual(inspect_status(work)['status'],'voice_passed')
            with patch.object(typeset_b,'export_word') as exporter, patch.object(
                    typeset_b,'inspect_china_social_sciences_docx',return_value=CHECK):
                typeset_b.typeset_work_dir(work)
                self.assertEqual(exporter.call_args.args[0].name,'manuscript.revised.md')
            self.assertEqual((work/'manuscript.md').read_text(encoding='utf8'),ORIGINAL)
            write_json(work/'references.json',[{'id':'changed'}])
            self.assertFalse(voice_b.prepare(work)['reusable'])
            voice_b.configure(work,False)
            self.assertEqual(voice_b.export_source(work).name,'manuscript.md')

    def test_recovery_and_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            (work/'manuscript.md').write_text(ORIGINAL,encoding='utf8')
            write_json(work/'references.json',[])
            req=voice_b.prepare(work)
            with patch.object(voice_b,'check_manuscript',side_effect=[CHECK,{**CHECK,'stats':{'body_chars':12000}}]):
                report=voice_b.receive(work,ORIGINAL,req['request_id'])
            self.assertIn('body_chars',{v['field'] for v in report['differences']})
            self.assertEqual(report['status'],'needs_recovery')
            with self.assertRaises(ValueError):
                voice_b.receive(work,ORIGINAL,'wrong')
            self.assertFalse(build_parser().parse_args(['start','demo','--no-voice-edit']).voice_edit)

    def test_native_restarts_interrupted_submission_and_reuses_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / 'manuscript.md').write_text(ORIGINAL, encoding='utf8')
            write_json(work / 'references.json', [])
            request_id = voice_b.prepare(work)['request_id']
            folder = work / 'voice_runs' / request_id
            folder.mkdir(parents=True)
            (folder / 'events.jsonl').write_text('{"type":"turn.started"}\n', encoding='utf8')
            (folder / 'result.json').write_text('{"manuscript":"incomplete"}', encoding='utf8')
            control = Path(voice_b.__file__).resolve().parents[3] / '00_项目控制/v009_第9版/tools'
            sys.path.insert(0, str(control))
            import topic_funnel
            with patch.object(voice_b, 'check_manuscript', return_value=CHECK), patch.object(
                    topic_funnel, 'invoke_stage', return_value=({'manuscript': ORIGINAL}, 'fixture', [])) as provider:
                self.assertEqual(voice_b.run_native(work)['status'], 'passed')
                self.assertTrue((folder / 'interrupted_results/001.json').is_file())
                self.assertTrue(voice_b.run_native(work)['reused'])
                self.assertEqual(provider.call_count, 1)
                self.assertEqual(provider.call_args.args[2], {'manuscript': ORIGINAL})
