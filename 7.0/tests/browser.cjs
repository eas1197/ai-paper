const {chromium}=require('playwright'),cp=require('child_process'),fs=require('fs');
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
 const page=await browser.newPage({viewport:{width:1440,height:900}}),issues=[];
 page.setDefaultTimeout(6000);
 page.on('pageerror',e=>issues.push(String(e)));page.on('console',m=>{if(m.type()==='error')issues.push(m.text())});
 page.on('dialog',d=>d.accept());
 const port=process.argv[2]||'18766';const base='http://127.0.0.1:'+port+'/';
 const snap=async name=>{await page.waitForTimeout(350);await page.screenshot({path:'docs/screens/'+name+'.png'});console.log(name,(await page.locator('body').innerText()).slice(-120))};
 await page.goto(base);await page.locator('[data-new]').first().waitFor();
 await snap('home');
 await page.locator('[data-new]').first().click();
 await page.fill('[name=name]','离线验收 · 合成样例 '+Date.now().toString().slice(-4));
 await page.selectOption('[name=case_source]','local');
 await page.setInputFiles('[name=files]',{name:'样例访谈.txt',mimeType:'text/plain',buffer:Buffer.from('合成验收材料，不用于科研。')});
 await snap('create');
 await page.locator('#create-form button[type=submit]').click();
 await page.waitForURL(/#project/);
 const id=page.url().split('/')[4];console.log(id);
 const state=async()=> (await (await page.request.get(base+'api/state')).json()).projects.find(p=>p.id===id);
 if(!(await state()).files.some(f=>f.path.endsWith('样例访谈.txt')))throw Error('upload');
 await page.goto(base+'#project/'+id+'/materials');await snap('materials');
 cp.execFileSync('.venv/Scripts/python.exe',['-X','utf8','tests/fixture.py',id,port],{stdio:'inherit'});
 await page.reload();await page.waitForTimeout(350);
 for(let [width,height] of [[1366,768],[1440,900],[1920,1080]]){
 await page.setViewportSize({width,height});
 for(let hash of ['home','folder','topic','evaluation','writing','files','outputs','settings',...['overview','topic','literature','analysis','materials','plan','writing','voice','export','history'].map(h=>'project/'+id+'/'+h)]){
 await page.goto(base+'#'+hash);await page.waitForTimeout(100);
 if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1))issues.push([width,hash,'overflow']);
 if(width===1440&&['evaluation','settings','project/'+id+'/overview'].includes(hash))await snap(hash.split('/').pop());
 }}
 await page.setViewportSize({width:1440,height:900});
 await page.goto(base+'#project/'+id+'/writing');await snap('writing');
 await page.locator('[data-preview$=".md"]').first().click();await snap('reader');
 await page.keyboard.press('Escape');await page.goto(base+'#project/'+id+'/export');
 await page.locator('[data-run=export]').first().click();
 for(let i=0;i<60;i++){await page.waitForTimeout(500);if(['已完成','失败'].includes((await state()).status))break}
 const last=await state();console.log(last.status,last.log.slice(-300));
 if(last.status!=='已完成')throw Error('export');
 await page.reload();await snap('export');await page.goto(base+'#home');await snap('dashboard');
 const file=last.files.find(f=>f.path.endsWith('.docx'));
 const response=await page.request.get(base+'api/file?'+new URLSearchParams({id,path:file.path,download:'1'}));
 if((await response.body()).slice(0,2).toString()!=='PK')throw Error('docx');
 console.log('issues',issues);fs.writeFileSync('docs/browser.json',JSON.stringify({widths:[1366,1440,1920],pages:18,upload:true,reopen:true,export:true,issues},null,2));if(issues.length)process.exitCode=1;
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})

