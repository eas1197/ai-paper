import json, tempfile, threading, unittest, time, sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch
import server

class LocalTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        change=patch.object(server,'HOME',Path(tmp.name))
        change.start()
        self.addCleanup(change.stop)
        self.s=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.addCleanup(self.s.server_close)
        threading.Thread(target=self.s.serve_forever,daemon=True).start()
        self.addCleanup(self.s.shutdown)
        self.id=self.call('create',dict(name='隔离测试',config={'case_source':'local'}))['id']
    def call(self,path,data=None,header=True):
        body=data if isinstance(data,bytes) else (json.dumps(data).encode() if data!=None else None)
        req=Request(f'http://127.0.0.1:{self.s.server_port}/api/'+path,body,{'X-Paper':'7'} if header else {})
        with urlopen(req,timeout=10) as r:return json.load(r)
    def test_isolation(self):
        for name in ('../server.py','%2e%2e/x.txt','C:/x.txt','CON.txt','foo.exe'):
            with self.assertRaises(HTTPError):self.call('upload?id='+self.id+'&path='+name,b'sample')
        with self.assertRaises(HTTPError):self.call('settings',{},False)
        with self.assertRaises(HTTPError):self.call('run',dict(id=self.id,action='shell'))
        with self.assertRaises(HTTPError):self.call('file?id='+self.id+'&path=project.json')
    def test_checkpoint_and_version(self):
        path='upload?id='+self.id+'&path=group/review_report'
        self.call(path+'.json',b'{}')
        with self.assertRaises(HTTPError):self.call(path+'.json',b'{}')
        self.call(path+'-2.json',b'{}')
        p=self.call('state')['projects'][0]
        self.assertEqual(p['config']['review_report'],'materials/group/review_report-2.json')
        self.assertEqual(len(p['files']),2)
        self.assertIn('topic',p['actions'])
    def test_pause_at_command_boundary(self):
        cmd=[sys.executable,'-c','import time;time.sleep(.4)']
        with patch.object(server.engine,'prepare',lambda p:p),patch.object(server.engine,'commands',lambda p,c:{'fixture':cmd}):
            self.call('run',dict(id=self.id,action='fixture'))
            self.call('pause',dict(id=self.id))
            self.assertEqual(self.call('state')['projects'][0]['status'],'暂停中')
            for _ in range(100):
                if not server.jobs:break
                time.sleep(.04)
            self.assertEqual(self.call('state')['projects'][0]['status'],'等待继续')
    def test_settings(self):
        self.call('settings',{'target_words':17500,'api_key':'never'})
        view=self.call('state')
        self.assertEqual(view['settings']['target_words'],17500)
        self.assertNotIn('never',str(view))
        self.assertEqual(view['projects'][0]['config']['target_words'],18000)


    def test_stata_metadata(self):
        import pandas as pd, io
        ident=self.call("create",dict(name="定量离线测试",config={"workflow":"quant"}))["id"]
        buf=io.BytesIO()
        pd.DataFrame({"example":[1,2]}).to_stata(buf,write_index=False)
        self.call("upload?id="+ident+"&path=example.dta",buf.getvalue())
        for action in ["discover","metadata"]:
            self.call("run",dict(id=ident,action=action))
            for _ in range(500):
                if not server.jobs:break
                time.sleep(.05)
            row=next(x for x in self.call("state")["projects"] if x["id"]==ident)
            self.assertEqual(row["status"],"等待继续",row["log"])
            self.assertEqual(row["details"]["usage"]["calls"],0)
        self.assertEqual(row["details"]["status"],"metadata")
        self.assertFalse("topic" in row["actions"])
