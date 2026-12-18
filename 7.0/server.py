"""AI-Paper local service and project CLI. No network listener beyond loopback."""
import argparse, datetime, json, os, re, shutil, subprocess, sys, threading, uuid, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, quote
from backend import engine

ROOT=Path(__file__).resolve().parent
HOME=ROOT/'workspace'
lock=threading.RLock()
jobs={}
def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='microseconds')
def read(p):
    return json.loads(p.read_text('utf8')) if p.exists() else {}
def save(p,d):
    tmp=p.with_suffix('.new')
    tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2),'utf8')
    tmp.replace(p)
def project(i):
    if not re.fullmatch('[a-f0-9]{12}',i) or not (HOME/i/'project.json').is_file():
        raise ValueError('找不到项目')
    return HOME/i
def safe(root,name):
    if not name or any(not part or part in ('.','..') or part.endswith((' ','.')) or Path(part).is_reserved()
        or re.search(r'[\\:*?"<>|\x00-\x1f]',part) for part in name.split('/')):
        raise ValueError('文件名无效')
    path=(root/name).resolve()
    if not path.is_relative_to(root.resolve()):raise ValueError('超出项目范围')
    return path
def clean(s):
    return re.sub(r'(?i)(?:sk-[\w-]{12,}|bearer\s+\S+|(?:api[_-]?key|access_token|refresh_token|password|authorization)["\s:=]+[^,\n}]+)','[已隐藏]',s)
def config(data):
    if data.get("execution_mode","external")!="external":
        raise ValueError("API 自动运行尚未开放")
    c={k:v for k,v in data.items() if k in engine.defaults() and k!='materials'}
    if c.get('case_source','web') not in ('web','local') or c.get('mode','formal') not in ('formal','dev'):
        raise ValueError('材料或写作模式无效')
    for k in ('target_words','budget_input_tokens'):
        if c.get(k)!=None and (type(c[k])!=int or c[k]<=0):raise ValueError('篇幅和预算须为正整数')
    if c.get("workflow","funnel") not in ("quant","funnel"):raise ValueError("项目入口无效")
    if c.get("workflow")=="quant":c.update(case_source="local",theme="")
    if c.get('case_source')=='web' :c['theme']=''
    if c.get('research_route','B')!='B':raise ValueError('该入口仅支持路线 B')
    if not str(c.get('discipline' ,'社会学')).strip():raise ValueError('请填写学科')
    return c
def settings():
    return engine.defaults()|read(HOME/'settings.json')
def create(name,c):
    if not name.strip() or len(name)>160:raise ValueError('请填写项目名称，最多160字')
    cfg=settings()|config(c)
    p=HOME/uuid.uuid4().hex[:12]
    p.mkdir(parents=True)
    save(p/'project.json',dict(id=p.name,name=name.strip(),config=cfg,status='草稿',updated=now()))
    return {'id':p.name}
def upload(p,name,data):
    dst=safe(p/'materials',name)
    if dst.suffix.lower() not in '.txt .md .docx .csv .xlsx .pdf .json .jsonl .dta .sav .zsav .doc .rtf .tsv'.split():
        raise ValueError('不支持该类型')
    dst.parent.mkdir(parents=True,exist_ok=True)
    if dst.exists():raise ValueError('同名资料已存在，请改名保留版本')
    with dst.open('xb') as f:f.write(data)
    meta=read(p/'project.json')
    for key in ('review_report','external_batch','outline_response','draft_response','voice_response'):
        if re.fullmatch(key+r'(?:-\d+)?\.json',dst.name):meta['config'][key]=dst.relative_to(p).as_posix()
    meta['updated']=now()
    save(p/'project.json',meta)
def listed(p):
    for sub in ('materials','writing','history','engine/quant','engine/00_项目控制/v009_第9版/runs_funnel','engine/00_项目控制/v009_第9版/runs_candidate'):
        for f in (p/sub).rglob('*'):
            if f.is_file() and f.resolve().is_relative_to(p) and f.suffix.lower() in '.txt .md .json .docx .csv .pdf .tsv .xlsx .dta .sav .zsav .doc .jsonl .rtf'.split() and not re.search('credential|cookie|secret|auth_token|password|api_key',f.name,re.I):
                yield f
def handoff(p, checkpoint, actions, port, status, workflow):
    entry = "06_数据方法与分析/v004_第4版/tools/stage06.py" if workflow=="quant" else "socioweave.py"
    url=f"http://127.0.0.1:{port}/api"
    return f"""请在 Codex 或 Antigravity 接管 AI-Paper 7.0 项目 {p.name}。只做我本次授权的任务。
软件目录 {ROOT}，先读 AGENTS.md、docs/STATUS.md、docs/ARCHITECTURE.md。
工作目录 {p}，读取 project.json，沿用本项目已有科研规则和检查点。当前{status}，恢复位置 {checkpoint}。
先 GET {url}/project?id={p.name} 核对最新状态、files 和 actions，核实目录和 ID。服务未启动时先启动本项目工作台，禁止另建项目。
当前可用操作 {", ".join(actions) or "暂无，先查状态和待办"}。运行中先等待。仅在需要时调用已有程序入口 {p/"engine"/entry}，首次运行由服务准备引擎。优先通过同一服务执行，避免并发。
阶段成果由你直接 POST 原契约文件字节到 {url}/upload?id={p.name}&path=文件名，使用 review_report.json、external_batch.json、outline_response.json、draft_response.json 或 voice_response.json，重名加 -2 等序号。重新读取 actions 后 POST {url}/run，JSON 为 {{"id":"{p.name}","action":"当前允许的动作"}}。所有 POST 带 X-Paper: 7。等命令结束后核对真实阶段检查和错误。无需用户传递 JSON。
保留已有成果，不能绕过独立评阅、冻结或保真校验。未获授权不得联网、调用模型或外发资料。"""

def view(p,port=8765):
    meta=read(p/'project.json')
    details=engine.inspect_project(p)
    stage='项目配置'
    for key,label in zip(('topic','literature','analysis','writing','voice','export'),('选题','文献','分析','写作','全文统修','成果导出')):
        if details['phases'][key]['status']!='not_started':stage=label
    usage=details['usage']
    if meta['status'] in ('运行中','暂停中') and p.name not in jobs:
        meta['status']='等待继续'
    log=p/'run.log'
    tail=''
    if log.exists():
        with log.open('rb') as f:
            f.seek(max(0,log.stat().st_size-10000))
            tail=clean(f.read().decode('utf8','replace'))
    details.update(task=meta.get('action') if p.name in jobs else None,
        error=tail.strip().splitlines()[-1] if meta['status']=='失败' and tail.strip() else None,
        resume=stage if meta['status'] in ('等待继续','失败') else None)
    if meta['config'].get('workflow')=='quant':
        details['pending']='导入 DTA、SAV、ZSAV 或 CSV，检查元数据。协议冻结与模型分析使用独立的定量 CLI。'
    phase=details['phases']['literature']['status']
    if phase in ('preliminary_review','design_review','final_review','materials_pending','S02','S03','S05','S06'):
        details['pending']='准备评阅材料，导入独立评阅报告 review_report.json'
    elif details['status']=='outline_request':details['pending']='导入细纲 outline_response.json'
    elif details['status']=='draft_request':details['pending']='导入正文 draft_response.json'
    actions=list(engine.commands(p,meta['config'])) if p.name not in jobs else []
    funnel,formal,writing=engine._paths(p)
    base=writing if writing.is_dir() else formal if formal and formal.is_dir() else funnel
    checkpoint=next((f for f in ("typeset_report.json","voice_check.json","voice_request.json","draft_check.json","draft_request.json","outline_check.json","outline_request.json","staged_topic.json","research_handoff.json","status.json","run_manifest.json") if (base/f).is_file()),None)
    location=(base/checkpoint).relative_to(p).as_posix() if checkpoint else 'project.json'
    if meta['config'].get('workflow')=='quant':
        files=list((p/'engine/quant').rglob('*.json'))
        if files:location=max(files,key=lambda f:f.stat().st_mtime_ns).relative_to(p).as_posix()
    if details['status']!='not_started' and meta['status']=='草稿':
        meta['status']='等待继续'
    if details['phases']['export']['status']=='passed' and meta['status']=='等待继续':
        meta['status']='已完成'
    details['checkpoint']=location
    if meta['status'] in ('等待继续','失败'):details['resume']=stage+' · '+location
    meta['config'].setdefault('execution_mode','external')
    return dict(meta,stage=stage,handoff=handoff(p,location,actions,port,meta['status'],meta['config'].get('workflow')),directory=str(p),details=details,tokens=None if usage.get('unknown_invocations') else (usage.get('input_tokens') or 0)+(usage.get('output_tokens') or 0),
        files=[dict(path=f.relative_to(p).as_posix(),size=f.stat().st_size) for f in listed(p)],
        actions=actions,log=tail)
def state(port=8765):
    rows=[]
    for f in HOME.glob('*/project.json'):
        try:rows.append(view(f.parent,port))
        except Exception as ex:rows.append(dict(id=f.parent.name,name=f.parent.name,status='失败',stage='读取项目',log=clean(str(ex)),updated='',files=[],actions=[],config={},details={},tokens=0))
    return dict(projects=sorted(rows,key=lambda r:r['updated'],reverse=True),defaults=engine.defaults(),settings=settings(),
        workspace=str(HOME),providers={'Codex CLI':'已安装，登录未验证' if shutil.which('codex') else '未检测到','外部智能体':'通过文件交接','排版':'中国社会科学 · Word'})
def run(p,action):
    meta=read(p/'project.json')
    cmd=engine.commands(p,meta['config']).get(action)
    if action=="topic" and meta["config"]["case_source"]=="local":
        if not any(f.suffix.lower() in {".txt",".docx",".md",".csv"} for f in (p/"materials").rglob("*") if f.is_file()):
            raise ValueError("本地选题需要 TXT、DOCX、MD 或 CSV 材料")
    if not cmd:raise ValueError('当前阶段不可执行此操作')
    jobs[p.name]=action
    meta.update(status='运行中',updated=now(),action=action)
    save(p/'project.json',meta)
    def worker():
        code=1
        with (p/'run.log').open('a',encoding='utf8') as log:
            print(now(),action,file=log,flush=True)
            try:
                cwd=engine.prepare(p)
                if action in ("metadata","discover"):Path(cmd[-1]).parent.mkdir(exist_ok=True,parents=True)
                if (p/'writing').is_dir():
                    shutil.copytree(p/'writing',p/'history'/uuid.uuid4().hex[:10]/'writing')
                env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
                budget=meta['config'].get('budget_input_tokens')
                if budget:env.update(AI_PAPER_RUN_INPUT_TOKENS=str(budget),AI_PAPER_TOKEN_SCOPE=str(p))
                if action=='prepare':
                    result=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=log,env=env)
                    code=result.returncode
                    if not code:
                        folder=engine._paths(p)[1]
                        save(folder/('review_task_'+uuid.uuid4().hex[:8]+'.json'),json.loads(result.stdout))
                else:
                    code=subprocess.run(cmd,cwd=cwd,stdout=log,stderr=log,env=env).returncode
            except Exception as ex:print(str(ex),file=log)
        with lock:
            saved=read(p/'project.json')
            if not code:
                consumed={'review':'review_report','external_batch':'external_batch','save_outline':'outline_response','save_draft':'draft_response','voice_apply':'voice_response'}
                saved['config'].pop(consumed.get(action),None)
            saved.update(status='失败' if code else '已完成' if action=='export' else '等待继续',updated=now(),exitcode=code)
            save(p/'project.json',saved)
            jobs.pop(p.name)
    threading.Thread(target=worker).start()

class Handler(BaseHTTPRequestHandler):
    def answer(self,data,kind='application/json; charset=utf-8',code=200,filename=None):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        if filename:self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(filename))
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def handle_request(self):
        port=self.server.server_port
        if self.headers.get('Host') not in (f'127.0.0.1:{port}',f'localhost:{port}'):raise ValueError('仅限本机')
        url=urlsplit(self.path)
        route=url.path
        q=dict(parse_qsl(url.query))
        if self.command=='GET':
            if route=='/api/state':
                with lock:result=state(port)
                return self.answer(result)
            if route=='/api/project':
                with lock:result=view(project(q['id']),port)
                return self.answer(result)
            if route=='/api/file':
                p=project(q['id'])
                f=safe(p,q['path'])
                if f not in listed(p):raise ValueError('不可读取')
                if q.get('download'):return self.answer(f.read_bytes(),'application/octet-stream',filename=f.name)
                if f.stat().st_size>5000000:raise ValueError('请下载大文件查看')
                return self.answer(clean(f.read_text('utf-8-sig',errors='replace')).encode(),'text/plain; charset=utf-8')
            if route=='/favicon.ico':return self.answer(b'',code=204)
            kind={'/':'text/html','/styles.css':'text/css','/app.js':'text/javascript'}.get(route)
            if not kind:return self.answer({},code=404)
            return self.answer((ROOT/'frontend'/(route[1:] or 'index.html')).read_bytes(),kind+'; charset=utf-8')
        if self.headers.get('X-Paper')!='7':raise ValueError('请求缺少应用标识')
        size=int(self.headers.get('Content-Length',0))
        if not 0<=size<=100*1024*1024:raise ValueError('单个文件上限100 MB')
        raw=self.rfile.read(size)
        data=q if route=='/api/upload' else json.loads(raw)
        with lock:
            if route=='/api/create':return self.answer(create(data['name'],data['config']))
            if route=='/api/settings':save(HOME/'settings.json',config(data))
            else:
                p=project(data['id'])
                meta=read(p/'project.json')
                if route=='/api/open':save(p/'project.json',dict(meta,updated=now()))
                elif route=='/api/pause' and p.name in jobs:save(p/'project.json',dict(meta,status='暂停中'))
                elif p.name in jobs:raise ValueError('当前步骤正在运行')
                elif route=='/api/upload':upload(p,q['path'],raw)
                elif route=='/api/run':run(p,data['action'])
                else:raise ValueError('操作不可用')
        self.answer({'ok':True})
    def do_GET(self):
        try:self.handle_request()
        except (ConnectionError,BrokenPipeError):pass
        except Exception as ex:self.answer({'error':clean(str(ex))},code=400)
    do_POST=do_GET

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--test',action='store_true')
    parser.add_argument('--state',action='store_true')
    parser.add_argument('--run',nargs=2,metavar=('ID','ACTION'))
    args=parser.parse_args()
    if args.test:HOME=ROOT/'.codex-task-temp'/('browser-'+str(args.port))
    HOME.mkdir(parents=True,exist_ok=True)
    if args.state:print(json.dumps(state(args.port),ensure_ascii=False))
    elif args.run:
        run(project(args.run[0]),args.run[1])
        for thread in threading.enumerate():
            if thread!=threading.current_thread():thread.join()
        sys.exit(read(project(args.run[0])/'project.json')['exitcode'])
    else:
        server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
        url=f'http://127.0.0.1:{server.server_port}/'
        print(url,flush=True)
        if args.open:webbrowser.open(url)
        server.serve_forever()

