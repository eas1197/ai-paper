// Local-only Edge test. The agent side uses the existing project service and V16 fixtures.
const {chromium}=require('playwright'),cp=require('node:child_process'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const py=path.resolve('.venv/Scripts/python.exe'),port=Number(process.argv[2]||18781),base='http://127.0.0.1:'+port;
const workspace=path.resolve('.codex-task-temp/browser-'+port);
assert(!fs.existsSync(workspace),'Use a fresh port for the isolated test');
const service=cp.spawn(py,['-B','server.py','--test','--port',String(port)],{windowsHide:true,stdio:['ignore','pipe','inherit']});
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 let browser;
 try {
 await new Promise((resolve,reject)=>{service.stdout.once('data',resolve);service.once('exit',reject)});
 browser=await chromium.launch({channel:'msedge',headless:true});
 const context=await browser.newContext({permissions:['clipboard-read','clipboard-write']});
 const page=await context.newPage(),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.setDefaultTimeout(15000);
 await page.goto(base);
 await page.locator('[data-new]').first().click();
 assert.equal(await page.inputValue('[name=execution_mode]'),'external');
 assert(await page.locator('[name=execution_mode] option[value=api]').evaluate(option=>option.disabled));
 await page.fill('[name=name]','离线工程接管测试');
 await page.locator('#create-form button[type=submit]').click();
 await page.waitForURL(/#project/);
 const id=page.url().split('/')[4],dir=path.join(workspace,id);
 await page.locator('[data-copy-handoff]').click();
 const prompt=await page.evaluate(()=>navigator.clipboard.readText());
 assert(prompt.includes(dir)&&prompt.includes(base+'/api/project?id='+id)&&prompt.includes('project.json'));
 async function api(route,body){
  const r=await fetch(base+'/api/'+route,body?{method:'POST',headers:{'X-Paper':'7','Content-Type':'application/json'},body:JSON.stringify(body)}:{});
  const obj=await r.json();assert(r.ok,obj.error);return obj;
 }
 const read=()=>api('project?id='+id);
 const job=async action=>{
   assert((await read()).actions.includes(action),action);
   await api('run',{id,action});
   for(let n=0;n<160;n++){
     await wait(150);let p=await read();
     if(p.status==='运行中')continue;
     assert.equal(p.exitcode,0,p.log.slice(-400));return p;
   }throw Error('timeout '+action);
 };
 assert.equal((await read()).directory,dir);
 const fixture=code=>cp.execFileSync(py,['-B','-c',String.raw
`import sys,json
from pathlib import Path
from backend import engine
sys.path.insert(0,str(engine.TEMPLATE/engine.WRITING.parent/'tests'))
from test_logic_plan import _make_fake_upstream,make_outline
p=Path(sys.argv[1])
`+code,dir],{encoding:'utf8'});
 fixture(`
engine.prepare(p)
control=p/'engine'/engine.CONTROL
f=control/'runs_funnel/study'
f.mkdir(parents=True)
(f/'research_handoff.json').write_text(json.dumps(dict(winner='C01')))
formal=control/'runs_candidate/study_C01_formal'
formal.parent.mkdir(parents=True)
_make_fake_upstream(formal.parent).rename(formal)
(formal/'staged_topic.json').write_text(json.dumps(dict(status='frozen')))
`);
 await page.locator('[data-run=write]').waitFor();
 await job('write');
 await page.getByText('已生成细纲请求',{exact:true}).first().waitFor();
 const response=JSON.parse(fixture("request=json.loads((p/'writing/outline_request.json').read_text('utf8'))\nprint(json.dumps(make_outline(request['clean_brief']['research_question'],3)))"));
 await api('upload?id='+id+'&path=outline_response.json',response);
 await job('save_outline');
 await page.getByText('已保存细纲',{exact:true}).first().waitFor();
 const saved=await read();
 assert.equal(saved.details.checkpoint,'writing/outline_check.json');
 const files=['outline.json','outline_request.json','outline_check.json'].map(f=>path.join(dir,'writing',f));
 const snapshot=()=>files.map(f=>[fs.statSync(f).mtimeMs,fs.readFileSync(f,'utf8')]);
 const original=snapshot();
 await page.reload();
 assert((await page.locator('#handoff-content').innerText()).includes(saved.details.checkpoint));
 const next=await job('draft_request');
 assert.equal(next.details.status,'draft_request');
 assert.deepEqual(snapshot(),original);
 await page.getByText('已生成正文请求',{exact:true}).first().waitFor();
 assert.equal(next.details.usage.calls,0);
 await page.goto(base+'/#settings');
 await page.locator('fieldset[disabled] input[type=password]').waitFor();
 assert(await page.locator('fieldset[disabled] input[type=password]').isDisabled());
 await assert.rejects(api('settings',{execution_mode:'api'}),/尚未开放/);
 assert.deepEqual(errors,[]);
 const report={offline:true,created:true,clipboard:true,sharedProject:true,checkpoint:saved.details.checkpoint,originalUnchanged:true,downstream:next.details.status,liveRefresh:true,apiDisabled:true,modelCalls:0};
 fs.writeFileSync('docs/handoff-test.json',JSON.stringify(report,null,2));console.log(report);
 }finally{if(browser)await browser.close();service.kill()}
})().catch(err=>{console.error(err);process.exitCode=1});
