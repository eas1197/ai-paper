
"use strict";
const $ = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
const icons = {
  book:"<path d='M3 4h6c2 0 3 1 3 3v14c0-2-1-3-3-3H3z M21 4h-6c-2 0-3 1-3 3v14c0-2 1-3 3-3h6z M6 8h3m6 0h3M6 12h3m6 0h3'/>",
  home:"<rect x='3' y='3' width='7' height='7' rx='1'/><rect x='14' y='3' width='7' height='7' rx='1'/><rect x='3' y='14' width='7' height='7' rx='1'/><rect x='14' y='14' width='7' height='7' rx='1'/>",
  folder:"<path d='M3 6a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'/>",
  topic:"<circle cx='12' cy='12' r='9'/><path d='m16 8-2.5 5.5L8 16l2.5-5.5z'/>",
  evaluation:"<circle cx='12' cy='5' r='2'/><circle cx='5' cy='18' r='2'/><circle cx='19' cy='18' r='2'/><path d='m11 7-5 9m7-9 5 9M7 18h10'/>",
  writing:"<path d='M12 20H4V4h10m-5 11 1-4L18 3l3 3-8 8z'/>",
  files:"<path d='M4 4h7v16H4zm7 2h6l4 14h-6zM7 8h1m-1 4h1'/>",
  outputs:"<path d='M3 13h5l2 3h4l2-3h5v6H3zM12 3v9m-3-3 3 3 3-3'/>",
  settings:"<circle cx='12' cy='12' r='3'/><circle cx='12' cy='12' r='8'/><path d='M12 2v2m0 16v2m8-10h2M2 12h2m2.3-5.7L4.9 4.9m14.2 14.2-1.4-1.4m0-11.4 1.4-1.4M4.9 19.1l1.4-1.4'/>",
  plus:"<path d='M12 5v14M5 12h14'/>",
};
const icon = name => `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round">${icons[name]}</svg>`;
const nav = {home:"工作台", folder:"我的项目", topic:"选题", evaluation:"评判", writing:"写作", files:"文献与材料", outputs:"成果管理", settings:"系统设置"};
const stages = {overview:"概览", topic:"选题", literature:"文献", analysis:"理论分析", materials:"经验材料", plan:"写作规划", writing:"论文正文", voice:"全文统修", export:"导出成果", history:"历史与日志"};
const actions = {
  discover:"编制数据清单", metadata:"读取下一份数据的元数据",
  topic:"启动选题", prepare:"准备评阅材料", handoff:"确认并接续选题", advance:"继续研究", freeze:"冻结研究证据", write:"准备写作", voice_prepare:"准备全文统修", voice_run:"运行全文统修", review:"提交独立评阅", external_batch:"导入检索批次", save_outline:"保存细纲响应", draft_request:"生成正文写作请求", save_draft:"保存正文响应", voice_apply:"应用统修结果", export:"导出成果"
};
const fileUrl = (id,path,download=false) => `/api/file?${new URLSearchParams({id,path,...(download ? {download:"1"} : {})})}`;
const link = (id,stage="overview") => `#project/${encodeURIComponent(id)}/${stage}`;
const button = (label, attr="", primary=false) => `<button type="button" class="btn${primary?" primary":""}" ${attr}>${label}</button>`;
const newButton = () => button(`${icon("plus")} 新建研究项目`, 'data-new', true);
const num = value => typeof value === "number" ? value.toLocaleString("zh-CN") : "—";
const statusLabels = {not_started:"待开始",handoff_ready:"等待交接",initial:"初查",supplemental:"正式补查",literature_budget_exhausted:"检索预算用尽",design_review:"等待设计评阅",preliminary_review:"等待初查评阅",final_review:"等待终审",materials_pending:"等待补充经验材料",s08_ready:"等待冻结",frozen:"已冻结",outline_request:"已生成细纲请求",outline:"已保存细纲",draft_request:"已生成正文请求",requested:"请求已准备",passed:"已通过",needs_recovery:"需要恢复"};
const tag = value => `<span class="tag" data-status="${esc(value)}">${esc(statusLabels[value] || value || "待开始")}</span>`;
const changed = project => {
  if (!project.updated) return "—";
  const date = new Date(project.updated);
  return Number.isNaN(date.valueOf()) ? String(project.updated) : date.toLocaleString("zh-CN",{hour12:false});
};
const paths = project => Array.isArray(project.files) ? project.files : [];
let store = null;
let viewError = "";
let toastTimer;
let busy = false;

async function request(path, data, raw=false) {
  const options = data === undefined ? {cache:"no-store"} : {
    method:"POST",
    headers:{"X-Paper":"7",...(raw ? {} : {"Content-Type":"application/json"})},
    body:raw ? data : JSON.stringify(data)
  };
  const response = await fetch(`/api/${path}`, options);
  if (!response.ok) {
    const failure = await response.json().catch(() => ({}));
    throw new Error(failure.error || `请求失败（HTTP ${response.status}）`);
  }
  if (response.headers.get("Content-Type")?.includes("application/json")) return response.json();
  return response.text();
}

function showToast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {$("toast").hidden = true;}, 6200);
}

function route() {
  const [page="home", id, stage="overview"] = location.hash.slice(1).split("/");
  try {
    return {page:page || "home", id:id ? decodeURIComponent(id) : "", stage};
  } catch {
    return {page:"home"};
  }
}

function renderShell(page, project, stage) {
  const navLink = key => `<a class="nav-link" href="#${key}" ${page===key || (page==="project" && key==="folder")?'aria-current="page"':""}>${icon(key)}${nav[key]}</a>`;
  $("sidebar").innerHTML = `<a class="brand" href="#home"><span class="brand-mark">${icon("book")}</span><span><strong>AI-Paper</strong><small>社会科学研究工作台</small></span></a>
    <nav aria-label="主导航"><div class="nav-label">工作空间</div>${["home","folder"].map(navLink).join("")}
    <div class="nav-label">研究工具</div>${["topic","evaluation","writing","files","outputs"].map(navLink).join("")}</nav>
    <div class="nav-foot">${navLink("settings")}<p>AI-Paper 7.0 · 本地工作空间</p></div>`;
  $("breadcrumb").innerHTML = project
    ? `<a href="#folder">我的项目</a> &nbsp;/&nbsp; ${esc(project.name)} &nbsp;/&nbsp; <strong>${stages[stage] || stages.overview}</strong>`
    : `工作空间 &nbsp;/&nbsp; <strong>${nav[page] || "研究项目"}</strong>`;
  $("toolbar").innerHTML = newButton();
}

function header(title,description="",right="") {
  return `<div class="page-head"><div><h1>${esc(title)}</h1>${description?`<p>${esc(description)}</p>`:""}</div>${right}</div>`;
}

function empty(title, description, action="", large=false) {
  return `<div class="empty${large?" large":""}">
    ${large ? `<svg aria-hidden="true" width="116" height="84" viewBox="0 0 116 84" fill="none"><ellipse cx="57" cy="74" rx="45" ry="6" fill="#edf3f6"/><rect x="35" y="9" width="44" height="57" rx="5" transform="rotate(7 35 9)" fill="#e7f1f3" stroke="#adcad4"/><rect x="29" y="15" width="44" height="54" rx="5" fill="#fff" stroke="#7898a8"/><path d="M40 29h22m-22 9h18m-18 9h21m-21 9h11" stroke="#9ab1bf" stroke-width="1.5" stroke-linecap="round"/><circle cx="77" cy="58" r="12" fill="#d8ecee" stroke="#7aa7b1"/><path d="M77 53v10m-5-5h10" stroke="#346c7b" stroke-width="1.6" stroke-linecap="round"/><path d="M91 19v8m-4-4h8M20 37h5m-2.5-2.5v5" stroke="#adc2cf" stroke-linecap="round"/></svg>`:""}
    <h3>${esc(title)}</h3><p>${esc(description)}</p>${action}</div>`;
}

const projectLink = (p,stage="overview") => `<a href="${link(p.id,stage)}" data-open="${esc(p.id)}">${esc(p.name)}</a>`;
function table(projects,stage="overview") {
  if (!projects.length) return empty("还没有研究项目","创建项目后，可在这里查看进度并继续工作。",newButton(),true);
  return `<div class="scroll-table"><table><thead><tr><th>项目名称</th><th>当前阶段</th><th>状态</th><th>最近更新</th></tr></thead><tbody>${projects.map(p=>`<tr><td>${projectLink(p,stage)}</td><td>${esc(p.stage || "—")}</td><td>${tag(p.status)}</td><td>${esc(changed(p))}</td></tr>`).join("")}</tbody></table></div>`;
}

function panel(title,body,extra="") {
  return `<section class="panel"><div class="panel-head"><h2>${esc(title)}</h2>${extra}</div>${body}</section>`;
}

function counts(projects) {
  const tokens = projects.map(p=>p.tokens).filter(t=>typeof t === "number");
  const values = [
    ["研究项目",num(projects.length),"工作空间内的项目"],
    ["运行中",num(projects.filter(p=>p.status==="运行中").length),"正在执行的研究"],
    ["已完成",num(projects.filter(p=>p.status==="已完成").length),"研究状态已完成"],
    ["模型用量",tokens.length && tokens.length===projects.length ? num(tokens.reduce((a,b)=>a+b,0)) : "—","实际 Token"]
  ];
  return `<div class="metrics">${values.map(([label,value,subtitle])=>`<div class="metric"><span>${label}</span><b>${value}</b><small>${subtitle}</small></div>`).join("")}</div>`;
}

function dashboard(projects) {
  const recoverable = projects.filter(p=>["等待继续","失败","暂停中","运行中"].includes(p.status));
  const resume = recoverable.length
    ? `<ul class="list">${recoverable.slice(0,6).map(p=>`<li>${projectLink(p)} <div class="muted">${esc(p.stage || "阶段未记录")} · ${esc(p.status)}</div>${(p.actions || []).includes("advance") && p.status!=="运行中" ? button("继续研究",`data-run="advance" data-id="${esc(p.id)}"`) : ""}</li>`).join("")}</ul>`
    : empty("暂无待接续任务","运行检查点和等待处理的研究会显示在这里。");
  const exports = projects.filter(p=>phaseFiles(p,"export").length);
  return header("工作台","查看项目进度、接续研究和查阅成果。",`<a class="btn" href="#folder">${icon("folder")} 打开已有项目</a>`)
     + counts(projects)
     + `<div class="dashboard">${panel("最近项目",table(projects.slice(0,8)),`<a href="#folder">查看全部</a>`)}
     <aside>${panel("接续工作",resume)}${panel("已完成的成果",exports.length ? `<ul class="list">${exports.slice(0,5).map(p=>`<li>${projectLink(p,"export")}</li>`).join("")}</ul>` : empty("暂无导出成果","成果导出后可从这里打开。"))}</aside></div>`;
}

const configFields = {
  execution_mode:["执行方式",{external:"外部智能体接管",api:"API 自动运行（规划中）"}],
  workflow:["研究入口",{funnel:"选题与写作 · 方法由研究设计确定",quant:"定量分析 · 本地数据与元数据"}],
  discipline:["学科方向","text"],
  theme:["研究领域","text"],
  research_question:["指定研究问题","textarea"],
  case_source:["经验材料来源",{web:"联网经验材料",local:"本地经验材料"}],
  research_route:["研究路线",{B:"B（当前引擎配置）"}],
  mode:["运行模式",{formal:"正式",dev:"实验"}],
  target_words:["正文目标有效字符","number"],
  literature_count:["文献数量","number"],
  literature_sources:["文献来源","text"],
  literature_languages:["中英文文献配置","text"],
  journal:["目标期刊及排版体例","text"],
  budget_input_tokens:["输入 Token 预算","number"],
  auto_resume:["自动接续",{true:"开启",false:"关闭"}],
  human_checkpoint:["人工介入位置","text"],
  voice_edit:["全文语言统修",{"":"使用引擎默认","true":"启用","false":"关闭"}]
};
const coreFields = ["execution_mode","workflow","discipline","theme","research_question","case_source","research_route","mode"];

function field(key,current) {
  if (key==="execution_mode") return `<label>执行方式<select name="execution_mode"><option value="external" selected>外部智能体接管</option><option value="api" disabled>API 自动运行（规划中）</option></select></label>`;
  const [label,type] = configFields[key];
  const fallback = store.defaults || {};
  const supported = Object.hasOwn(fallback,key) && key!=="research_route";
  const value = current[key] ?? fallback[key] ?? "";
  const attributes = `name="${key}"${supported?"":" disabled"}`;
  let control;
  if (typeof type === "object") {
    const choices = Object.hasOwn(type,"") ? type : {"":"",...type};
    control = `<select ${attributes}>${Object.entries(choices).map(([k,v])=>`<option value="${esc(k)}"${k===String(value)?" selected":""}>${esc(v || "选择")}</option>`).join("")}</select>`;
  } else if (type==="textarea") {
    control = `<textarea ${attributes} rows="2">${esc(value)}</textarea>`;
  } else {
    control = `<input ${attributes} type="${type}"${type==="number"?' min="1" step="1"':""} value="${esc(value)}">`;
  }
  return `<label${type==="textarea"?' class="full"':""}>${label}${control}${supported?(key==="theme"?"<small>本地经验材料模式可指定领域。</small>":""):(key==="research_route"?"<small>此路线由当前引擎固定。</small>":"<small>当前接口未开放配置</small>")}</label>`;
}

function formFields(current, isCreate) {
  const main = isCreate ? coreFields : coreFields.filter(key=>key!=="research_question");
  return `<fieldset><legend>${isCreate?"基本信息":"项目默认值"}</legend><div class="fields">
    ${isCreate?'<label class="full">项目名称<input name="name" required maxlength="160" autocomplete="off"></label>':""}
    ${main.map(key=>field(key,current)).join("")}</div></fieldset>
    ${isCreate?`<p class="muted">定量入口仅处理本地数据。协议冻结和模型分析保留在定量 CLI。实验或正式模式用于写作，选题交接沿用正式配置。</p><fieldset><legend>本地材料</legend><div class="fields"><label>选择文件<input type="file" name="files" multiple></label><label>选择文件夹<input type="file" name="folder" webkitdirectory multiple></label></div><p class="muted">本地选题读取 TXT、DOCX、MD 和 CSV。其余文件可归档或供定量入口处理。</p><div data-local-preview hidden></div></fieldset>`:""}
    <details><summary>高级设置</summary><div class="fields">${Object.keys(configFields).filter(key=>!coreFields.includes(key)).map(key=>field(key,current)).join("")}</div></details>`;
}

function getConfig(form) {
  const result = {};
  for (const [key,value] of new FormData(form)) {
    if (!Object.hasOwn(configFields,key)) continue;
    const type = configFields[key][1];
    if (value==="") {
      if (key==="voice_edit") result[key] = null;
      continue;
    }
    result[key] = type==="number" ? Number(value) : ["voice_edit","auto_resume"].includes(key) ? value==="true" : value;
  }
  return result;
}

function createDialog() {
  $("dialog").innerHTML = `<div class="panel-head"><h2 id="dialog-title">新建研究项目</h2>${button("关闭",'data-close')}</div>
    <form id="create-form" class="form-body">${formFields(store.settings || {},true)}<div class="notice error" data-form-error hidden></div>
    <div class="inline-actions"><button class="btn primary" type="submit">创建项目</button>${button("取消",'data-close')}</div></form>`;
  $("dialog").showModal();
  bindCaseSource($("create-form"));
}

function bindCaseSource(form) {
  if (!form) return;
  const apply = () => {form.elements.theme.disabled = form.elements.case_source.value!=="local";};
  form.elements.case_source.addEventListener("change",apply);
  apply();
}

function evaluation() {
  const directions = [["学术文献网络","组织文献与引用关系。"],["核心文献识别","查找研究领域中的关键文献。"],["理论命题网络","整理命题、概念与解释之间的关系。"],["潜在假设发现","从理论关系中提出待检验的假设。"],["形式化推理","探索如何表达和检验命题之间的推理。"],["理论贡献评价","讨论研究如何推进既有解释。"]];
  return header("评判","理论发现与形式化推理") + `<p class="notice">规划中。评判是独立模块，现有研究可以直接进入写作。</p>`
    + panel("规划方向",`<ul class="list">${directions.map(([title,desc])=>`<li><h3>${title}</h3><p class="muted">${desc}</p></li>`).join("")}</ul>`);
}

function values(object) {
  if (!object || !Object.keys(object).length) return `<p class="muted">暂无记录</p>`;
  return `<dl>${Object.entries(object).map(([key,value])=>`<dt>${esc(configFields[key]?.[0] || key)}</dt><dd>${esc(typeof value==="object" && value!==null ? JSON.stringify(value) : value ?? "—")}</dd>`).join("")}</dl>`;
}

function plannedApiSettings() {
  return `<fieldset disabled><legend>API 自动运行（规划中）</legend><div class="fields">
    <label>模型提供方<input type="text"></label><label>Base URL<input type="url"></label>
    <label>API Key<input type="password" autocomplete="off"></label><label>模型名<input type="text"></label>
    <label>推理强度<input type="text"></label><label>Token 预算<input type="number"></label>
    <label class="full">分阶段配置<textarea rows="2"></textarea></label></div></fieldset>`;
}

function settings() {
  return header("系统设置","配置研究默认值、模型和本地工作空间。")
    + `<div class="project-grid"><div>${panel("研究默认配置",`<form id="settings-form" class="form-body">${formFields(store.settings || {},false)}${plannedApiSettings()}<div class="notice error" data-form-error hidden></div><button class="btn primary" type="submit">保存设置</button></form>`)}</div>
    <aside>${panel("工作空间",`<div class="panel-body">${values({"位置":store.workspace,"软件版本":"7.0"})}</div>`)}
    ${panel("模型连接",`<div class="panel-body">${values(store.providers)}</div>`)}
    ${panel("调用与诊断",`<div class="panel-body">${values({"工作空间 API":"已连接","实际用量":"请在工作台和项目概览查看","运行日志":"请在项目的历史与日志中查看"})}</div>`)}</aside></div>`;
}


const stagePattern = {
  topic:/topic|funnel|选题|候选|场域/i,
  literature:/litera|bibliog|doi|引用|文献/i,
  analysis:/metadata|datasets|analy|theory|matrix|s08|理论|经验矩阵/i,
  materials:/^materials[\\/]|fieldwork|interview|observation|经验材料|访谈|观察/i,
  plan:/logic_plan|outline|clean_brief|大纲|细纲/i,
  writing:/manuscript|draft|writing|正文|文稿/i,
  voice:/voice|revision|统修|修订/i,
  export:/export|typeset|成果|\.docx$|\.pdf$/i
};
function phaseFiles(project,stage) {
  const artifacts = project.details?.artifacts || {};
  const group = {topic:"topic",literature:"literature",analysis:"literature",materials:"materials",plan:"writing",writing:"writing",voice:"writing",export:"writing"}[stage];
  const listed = artifacts[group];
  return paths(project).filter(file=>{
    if (stage==="export" && /^materials[\\/]/i.test(file.path)) return false;
    if (stage==="materials" && stagePattern.materials.test(file.path)) return true;
    if (Array.isArray(listed)) {
      if (!listed.includes(file.path.replaceAll("\\","/"))) return stage==="export" && /^exports?[\\/]/i.test(file.path);
      if (["topic","literature","materials"].includes(stage)) return true;
    }
    const name = file.path.split(/[\\/]/).at(-1);
    return stagePattern[stage]?.test(name) || stage==="materials" && stagePattern.materials.test(file.path);
  });
}

function phaseDetails(project,stage) {
  const details = project.details || {};
  const key = {materials:"analysis",plan:"writing",history:"",overview:""}[stage] ?? stage;
  const data = details[key] || details.phases?.[key];
  if (!data || typeof data!=="object") return "";
  const names = {
    status:"状态",field:"研究场域",sources:"来源",events:"独立事件",question:"研究问题",
    candidates:"候选选题",comparison:"候选比较",selected:"最终选择",reason:"理由",
    task:"当前任务",resume:"恢复位置",error:"失败原因",words:"实际字符"
  };
  return panel("阶段记录",`<div class="panel-body">${Object.entries(data).map(([name,value])=>`<details${name==="status"?" open":""}><summary>${esc(names[name]||name)}</summary>${typeof value==="object"?`<pre>${esc(JSON.stringify(value,null,2))}</pre>`:`<p>${esc(value)}</p>`}</details>`).join("") || '<p class="muted">暂无记录</p>'}</div>`);
}

function fileList(project, files, inline=false) {
  if (!files.length) return empty("暂无文件","本阶段生成或导入的文件将在这里显示。");
  return `<ul class="list">${files.map(file=>{
    const path = file.path;
    const readable = /\.(md|txt|json|csv|log|yaml|yml|tsv|jsonl)$/i.test(path);
    return `<li><div class="inline-actions">${readable ? `<button type="button" class="btn" data-preview="${esc(path)}" data-id="${esc(project.id)}"${inline?" data-inline":""}>阅读</button>` : ""}
      <a class="btn" href="${fileUrl(project.id,path,true)}" download>下载</a>
      <span>${esc(path)}${typeof file.size==="number"?` <small class="muted">${num(file.size)} B</small>`:""}</span></div></li>`;
  }).join("")}</ul>`;
}

function projectPage(project,stage) {
  const config = project.config || {};
  const statuses = project.details?.phases || {};
  const actionButtons = (project.actions || []).filter(id=>Object.hasOwn(actions,id)).map(id=>button(actions[id],`data-run="${id}" data-id="${esc(project.id)}"`,id==="advance"));
  if (project.status==="运行中") actionButtons.push(button("完成当前命令后暂停",`data-pause="${esc(project.id)}"`));
  const navigation = `<nav class="tabs" aria-label="研究阶段">${Object.entries(stages).map(([id,label])=>`<a href="${link(project.id,id)}"${id===stage?' aria-current="page"':""}>${label}</a>`).join("")}</nav>`;
  const files = stage==="overview" || stage==="history" ? paths(project) : phaseFiles(project,stage);
  const overview = `<div class="panel-body">${values({"状态":project.status,"当前阶段":project.stage,"最近更新":changed(project),"实际 Token":num(project.tokens),"研究领域":config.theme,"学科方向":config.discipline,"当前任务":project.details?.task,"失败原因":project.details?.error,"恢复位置":project.details?.resume,"等待处理":project.details?.pending,"执行命令":actions[project.action],"退出状态":project.exitcode})}</div>`;
  const statusList = `<ul class="list">${Object.entries(statuses).map(([key,record])=>`<li><a href="${link(project.id,key)}">${stages[key] || esc(key)}</a> ${tag(record?.status)}</li>`).join("") || "<li class='muted'>尚未记录阶段状态</li>"}</ul>`;
  const writingTabs = ["plan","writing","voice"].includes(stage) ? `<nav class="inline-actions" aria-label="论文视图">${["plan","writing","voice"].map(id=>`<a class="btn${id===stage?" primary":""}" href="${link(project.id,id)}">${stages[id]}</a>`).join("")}</nav>` : "";
  let main = "";
  if (stage==="overview") main = panel("项目进度",statusList);
  if (stage==="history") main = panel("运行日志",`<div class="panel-body">${project.log ? `<pre>${esc(project.log)}</pre>`:"<p class='muted'>暂无运行日志</p>"}</div>`);
  if (stage==="materials") main = panel("导入材料",`<form id="upload-form" data-id="${esc(project.id)}" class="form-body"><div class="fields"><label>选择文件<input type="file" name="files" multiple></label><label>选择文件夹<input type="file" name="folder" webkitdirectory multiple></label></div><details><summary>人工交接文件</summary><p class="muted">使用约定文件名可绑定对应阶段。独立评阅 review_report.json，细纲 outline_response.json，正文 draft_response.json，统修 voice_response.json。再次交接可用带编号的文件名，例如 review_report-2.json。</p></details><div data-local-preview hidden></div><div class="notice error" data-form-error hidden></div><br><button class="btn primary" type="submit">导入材料</button></form>`);
  if (writingTabs) main = panel("论文阅读",`<div class="panel-body">${writingTabs}${config.research_question?`<p>${esc(config.research_question)}</p>`:""}
    ${stage==="voice" && files.some(file=>/\.md$/i.test(file.path)) && phaseFiles(project,"writing").some(file=>/\.md$/i.test(file.path) && !stagePattern.voice.test(file.path)) ? `<br>${button("原稿与修订稿对照",`data-compare data-id="${esc(project.id)}"` )}`:""}</div>`);
  const hasReader = !["overview","history"].includes(stage);
  const search = stage==="literature" ? `<form id="literature-search" class="panel-body" data-id="${esc(project.id)}"><label>查找文献<input name="query" type="search" placeholder="输入标题、作者、来源或关键词"></label><button class="btn" type="submit">搜索</button> <output aria-live="polite"></output></form>` : "";
  const list = `${search}<div id="current-file-list">${fileList(project,files,hasReader)}</div>`;
  const reader = hasReader ? `<section id="file-reader" class="panel" aria-live="polite" hidden></section>` : "";
  const handoff = typeof project.handoff==="string" && project.handoff.trim() ? panel("外部智能体接管",`<div class="panel-body"><pre id="handoff-content">${esc(project.handoff)}</pre></div>`,button("复制接管指令","data-copy-handoff",true)) : "";
  return header(project.name,"在同一项目内查阅研究阶段、材料和论文。") + navigation
    + `<div class="project-grid"><div>${handoff}${main}<div id="stage-evidence"></div>${phaseDetails(project,stage)}${panel(stage==="overview"?"项目文件":stage==="history"?"历史文件":`${stages[stage] || "阶段"}文件`,list)}${reader}</div>
    <aside>${panel("项目状态",overview)}${panel("可用操作",`<div class="panel-body inline-actions">${actionButtons.join("") || '<p class="muted">当前无可执行操作</p>'}</div>`)}
    ${panel("模型用量",`<div class="panel-body">${values(Object.fromEntries(Object.entries(project.details?.usage || {}).filter(([k])=>k!=="calls").map(([k,v])=>[({input_tokens:"输入 Token",cached_input_tokens:"其中缓存",output_tokens:"输出 Token",invocations:"调用次数",unknown_invocations:"未报用量的调用"})[k]||k,v])))}</div>`)}</aside></div>`;
}

function markdown(source) {
  // Escape source before adding a small set of reading elements.
  const sections = [];
  let block = [];
  let code = false;
  let list = "";
  const flush = () => { if (block.length) sections.push(`<p>${block.join("<br>")}</p>`); block=[]; };
  const closeList = () => {if (list) sections.push(`</${list}>`); list="";};
  const inline = line => esc(line).replace(/`([^`]+)`/g,"<code>$1</code>").replace(/\*\*([^*]+)\*\*/g,"<strong>$1</strong>");
  for (const line of String(source).split(/\r?\n/)) {
    if (/^\s*\`\`\`/.test(line)) {
      if (code) {sections.push(`<pre><code>${esc(block.join("\n"))}</code></pre>`); block=[];}
      else {flush();closeList();}
      code=!code;
      continue;
    }
    if (code) {block.push(line);continue;}
    const heading = /^(#{1,6})\s+(.+)$/.exec(line);
    const item = /^(\d+\.|[-*+])\s+(.+)$/.exec(line);
    if (heading) {
      flush();closeList();
      const level = Math.min(6,heading[1].length+1);
      sections.push(`<h${level} id="section-${sections.length}">${inline(heading[2])}</h${level}>`);
    } else if (item) {
      flush();
      const type = /^\d/.test(item[1])?"ol":"ul";
      if (list!==type) {closeList(); list=type; sections.push(`<${type}>`);}
      sections.push(`<li>${inline(item[2])}</li>`);
    } else if (!line.trim()) {
      flush();closeList();
    } else {
      closeList();block.push(inline(line));
    }
  }
  closeList();
  if (code) sections.push(`<pre><code>${esc(block.join("\n"))}</code></pre>`);
  else flush();
  return sections.join("");
}

function parseJson(data) {
  try {return typeof data==="string" ? JSON.parse(data) : data;} catch {return null;}
}

const recordLabels = {
  title:"标题", authors:"作者", author:"作者", year:"年份", journal:"期刊", source:"来源",
  url:"网址", doi:"DOI", abstract:"摘要", verification_status:"核验状态",
  evidence_status:"证据状态", fulltext_status:"全文核读状态", theoretical_use:"理论用途",
  citation_locations:"引用位置", topic:"选题", candidates:"候选选题", winner:"入选候选",
  decision:"选择依据", selection_reason:"选择理由", comparison:"候选比较", field:"研究场域",
  research_question:"研究问题", academic_question:"核心学术问题", practical_question:"现实疑问",
  specific_questions:"具体研究问题", events:"独立事件", original_locator:"原文位置", data:"数据",
  status:"状态", reason:"理由", word_count:"字符数", valid_chars:"有效字符",
  outline:"细纲", logic_plan:"论证大纲", sections:"章节", literature:"文献"
};

function structuredReader(content, depth=0) {
  if (content===null || typeof content!=="object") return '<span>'+esc(content ?? "—")+'</span>';
  if (depth>=4) return '<pre>'+esc(JSON.stringify(content,null,2))+'</pre>';
  if (Array.isArray(content)) return content.length
    ? '<ol class="record-list">'+content.map(entry=>'<li>'+structuredReader(entry,depth+1)+'</li>').join("")+'</ol>'
    : '<span class="muted">暂无条目</span>';
  return '<dl class="record-list">'+Object.entries(content).map(([key,value])=>'<dt>'+esc(recordLabels[key] || key)+'</dt><dd>'+structuredReader(value,depth+1)+'</dd>').join("")+'</dl>';
}

async function preview(id,path,inline=false) {
  const content = await request(`file?${new URLSearchParams({id,path})}`);
  const structured = /\.json$/i.test(path) ? parseJson(content) : null;
  const surface = inline ? $("file-reader") : $("dialog");
  if (!surface) return;
  surface.innerHTML = `<div class="panel-head"><h2 id="dialog-title">${esc(path)}</h2>${inline?"":button("关闭",'data-close')}</div>
    <div class="panel-body"><div class="inline-actions"><a class="btn" href="${fileUrl(id,path,true)}" download>下载文件</a><div id="chapter-picker" hidden><label>章节导航<select id="chapter-nav"></select></label></div></div><br>
    ${/\.md$/i.test(path) ? `<article class="prose">${markdown(content)}</article>`:structured ? structuredReader(structured) : `<pre>${esc(typeof content==="string"?content:JSON.stringify(content,null,2))}</pre>`}</div>`;
  if (inline) {surface.hidden=false;surface.scrollIntoView({block:"start"});}
  else $("dialog").showModal();
  const chapters = surface.querySelectorAll(".prose :is(h2,h3,h4)");
  if (chapters.length) {
    $("chapter-picker").hidden = false;
    $("chapter-nav").innerHTML = `<option value="">跳转到章节</option>${Array.from(chapters,h=>`<option value="${h.id}">${esc(h.textContent)}</option>`).join("")}`;
    $("chapter-nav").addEventListener("change", event=>$(event.target.value)?.scrollIntoView({block:"start"}));
  }
}

async function compare(id) {
  const p = store.projects.find(project=>project.id===id);
  const original = phaseFiles(p,"writing").filter(f=>/\.md$/i.test(f.path) && !stagePattern.voice.test(f.path));
  const revised = phaseFiles(p,"voice").filter(f=>/\.md$/i.test(f.path));
  const opts = files => files.map(file=>`<option>${esc(file.path)}</option>`).join("");
  $("dialog").innerHTML = `<div class="panel-head"><h2 id="dialog-title">原稿与修订稿对照</h2>${button("关闭",'data-close')}</div><div class="panel-body"><div class="fields compare-columns">
    <label>原稿<select id="original">${opts(original)}</select></label><label>修订稿<select id="revised">${opts(revised)}</select></label>
    <article id="original-text" class="prose"></article><article id="revised-text" class="prose"></article></div></div>`;
  $("dialog").showModal();
  const load = async key => {
    const choice = $(key);
    const content = await request(`file?${new URLSearchParams({id,path:choice.value})}`);
    const article = $(`${key}-text`);
    if (article && $(key)===choice) article.innerHTML = markdown(content);
  };
  for (const key of ["original","revised"]) {
    $(key).addEventListener("change",()=>load(key).catch(error=>showToast(error.message)));
  }
  await Promise.all([load("original"),load("revised")]);
}

function render() {
  const {page,id,stage} = route();
  const projects = store?.projects || [];
  const project = projects.find(item=>item.id===id);
  renderShell(page,project,stage);
  let body;
  if (!store) body = viewError ? `${header("工作空间暂不可用")}<p class="notice error" role="alert">${esc(viewError)}</p>${button("重新连接","data-refresh")}` : "<p role='status'>正在连接研究工作空间…</p>";
  else if (page==="home") body=dashboard(projects);
  else if (page==="project") body=project ? projectPage(project,stage) : header("项目暂不可用")+empty("找不到这个项目","请从当前工作空间的项目列表重新打开。",'<a class="btn" href="#folder">我的项目</a>');
  else if (page==="evaluation") body=evaluation();
  else if (page==="settings") body=settings();
  else {
    const selected = {topic:"topic",writing:"plan",files:"materials",outputs:"export"}[page] || "overview";
    const description = {folder:"管理工作空间中的研究项目。",topic:"打开项目，查看研究场域、候选选题及选择依据。",writing:"打开项目，查看论证大纲、细纲、正文和全文统修。",files:"打开项目，导入本地材料或查阅文献和来源。",outputs:"按项目查阅并下载已有成果。"}[page];
    const listing = page==="files" && projects.length ? `<ul class="list">${projects.map(p=>`<li>${esc(p.name)} · ${projectLink({...p,name:"文献"},"literature")} · ${projectLink({...p,name:"材料"},"materials")}</li>`).join("")}</ul>` : table(projects,selected);
    body=header(nav[page] || "我的项目",description)+panel("研究项目",listing);
  }
  $("main").innerHTML = (store && viewError ? `<p class="notice error" role="alert">${esc(viewError)} ${button("重试","data-refresh")}</p>`:"") + body;
  bindCaseSource($("settings-form")); if(project)showStageEvidence(project,stage);
}

async function refresh(redraw=true) {
  try {
    store = await request("state");
    viewError = "";
  } catch (error) {
    viewError = error.message;
  }
  if (redraw) render();
}

async function upload(id,form) {
  const files = [...(form.elements.files?.files || []),...(form.elements.folder?.files || [])];
  for (const file of files) {
    const query = new URLSearchParams({id,path:file.webkitRelativePath || file.name});
    try {
      await request(`upload?${query}`,file,true);
    } catch (error) {
      throw new Error(`${file.name}：${error.message}`);
    }
  }
  return files.length;
}

document.addEventListener("click",async event=>{
  const control = event.target.closest("[data-new],[data-close],[data-open],[data-pause],[data-run],[data-preview],[data-compare],[data-refresh],[data-copy-handoff]");
  if (!control) return;
  const {id,open,pause,run,preview:previewPath}=control.dataset;
  try {
    if (control.hasAttribute("data-close")) $("dialog").close();
    else if (control.hasAttribute("data-refresh")) await refresh();
    else if (control.hasAttribute("data-copy-handoff")) {
      const project = store?.projects.find(item=>item.id===route().id);
      if (!project?.handoff) return;
      await navigator.clipboard.writeText(project.handoff);
      showToast("接管指令已复制。");
    }
    else if (control.hasAttribute("data-new")) {
      if (store) createDialog(); else showToast("请先连接工作空间。");
    } else if (open && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      await request("open",{id:open});
      await refresh();
    } else if (previewPath) await preview(id,previewPath,control.hasAttribute("data-inline"));
    else if (control.hasAttribute("data-compare")) await compare(id);
    else if ((run || pause) && !busy) {
      if (run) {
        const network = ["topic","advance","voice_run"].includes(run);
        const text = `确认${actions[run]}？${network ? "此操作可能提交模型调用或联网检索。" : ""}沿用当前检查点。写作文件会保留历史副本，重新生成请求后应重新核验下游响应。`;
        if (!window.confirm(text)) return;
      }
      busy = true;
      control.disabled = true;
      try {
        await request(run?"run":"pause",run?{id,action:run}:{id:pause});
        await refresh();
        showToast(run?"运行请求已提交。":"暂停请求已提交。");
      } finally {
        busy=false;control.disabled=false;
      }
    }
  } catch (error) {showToast(error.message);}
});


async function searchLiterature(form) {
  const project = store.projects.find(p=>p.id===form.dataset.id);
  if (!project) return;
  const files = phaseFiles(project,"literature");
  const query = form.elements.query.value.trim().toLocaleLowerCase();
  const output = form.querySelector("output");
  const submit = form.querySelector('button[type="submit"]');
  const matches = new Set();
  if (query) {
    submit.disabled = true;
    output.textContent = "正在查找…";
    try {
      for (let offset=0; offset<files.length; offset+=8) {
        await Promise.all(files.slice(offset,offset+8).map(async file=>{
          if (file.path.toLocaleLowerCase().includes(query)) {
            matches.add(file.path);
          } else if (/\.(md|txt|json|jsonl|csv|tsv)$/i.test(file.path)) {
            try {
              const data=await request("file?"+new URLSearchParams({id:project.id,path:file.path}));
              const content=typeof data==="string"?data:JSON.stringify(data);
              if (content.toLocaleLowerCase().includes(query)) matches.add(file.path);
            } catch {
              // Large or unreadable files can still match by filename.
            }
          }
        }));
      }
    } finally {submit.disabled=false;}
  }
  if (!form.isConnected) return;
  const filtered=query ? files.filter(file=>matches.has(file.path)) : files;
  $("current-file-list").innerHTML = filtered.length || !query ? fileList(project,filtered,true) : empty("没有匹配的文献","可尝试标题中的部分文字、作者姓名或其他关键词。");
  output.textContent = query ? "找到 "+filtered.length+" 个文件" : "";
}

document.addEventListener("change",event=>{
  if (!(event.target instanceof HTMLInputElement) || event.target.type!=="file") return;
  const form = event.target.form;
  if (!form) return;
  const surface = form.querySelector("[data-local-preview]");
  if (!surface) return;
  const files = [...(form.elements.files?.files || []),...(form.elements.folder?.files || [])];
  surface.hidden = !files.length;
  surface.innerHTML = files.length ? '<br><label>预览待导入材料<select data-input-preview><option value="">选择文件</option>'+files.map((file,index)=>'<option value="'+index+'">'+esc(file.webkitRelativePath || file.name)+'</option>').join("")+'</select></label><div data-preview-body></div>' : "";
  const picker = surface.querySelector("[data-input-preview]");
  if (!picker) return;
  picker.addEventListener("change",async ()=>{
    const target=surface.querySelector("[data-preview-body]");
    const selected=picker.value;
    if (selected==="") {target.replaceChildren();return;}
    const file=files[Number(selected)];
    if (!/\.(md|txt|json|jsonl|csv|tsv|log)$/i.test(file.name)) {
      target.innerHTML='<p class="muted">这个文件可导入并下载查阅。当前阅读器支持文本、Markdown 和结构化文本。</p>';
      return;
    }
    try {
      const cap=200000;
      const content=await file.slice(0,cap).text();
      if (!target.isConnected || selected!==picker.value) return;
      target.innerHTML=(/\.md$/i.test(file.name)?'<article class="prose">'+markdown(content)+'</article>':'<pre>'+esc(content)+'</pre>')+
        (file.size>cap?'<p class="muted">此处为文件开头预览。</p>':"");
    } catch (error) {showToast(error.message);}
  });
  if (files.length===1) {
    picker.value="0";
    picker.dispatchEvent(new Event("change"));
  }
});

document.addEventListener("submit",async event=>{
  const form = event.target;
  if (form.id==="literature-search") {
    event.preventDefault();
    await searchLiterature(form);
    return;
  }
  if (!["create-form","upload-form","settings-form"].includes(form.id)) return;
  event.preventDefault();
  if (busy) return;
  busy=true;
  const errorBox = form.querySelector("[data-form-error]");
  const submit = form.querySelector("button[type=submit]");
  errorBox.hidden=true;
  submit.disabled=true;
  try {
    if (form.id==="create-form") {
      const {id} = await request("create",{name:form.elements.name.value.trim(),config:getConfig(form)});
      $("dialog").close();
      try {
        await upload(id,form);
        showToast("研究项目已创建。");
      } catch (error) {
        showToast(`项目已创建，部分材料需重新导入。${error.message}`);
      }
      location.hash = link(id);
    } else if (form.id==="settings-form") {
      await request("settings",getConfig(form));
      showToast("设置已保存。");
    } else {
      const count=await upload(form.dataset.id,form);
      showToast(count ? `已导入 ${count} 个文件。` : "请选择要导入的文件。");
    }
    await refresh();
  } catch (error) {
    errorBox.textContent=error.message;
    errorBox.hidden=false;
  } finally {
    submit.disabled=false;
    busy=false;
  }
});

window.addEventListener("hashchange",render);
refresh();
function preserveCurrentView() {
  const main = $("main");
  const active = document.activeElement;
  const selection = window.getSelection();
  return busy || $("dialog").open || route().page==="settings"
    || main.contains(active) && active.matches("input,select,textarea,[contenteditable],summary")
    || $("file-reader")?.hidden===false
    || Boolean(main.querySelector("#stage-evidence details[open], [data-local-preview]:not([hidden])"))
    || Boolean($("literature-search")?.elements.query.value)
    || Boolean(selection && !selection.isCollapsed && main.contains(selection.anchorNode));
}

let polling = false;
setInterval(async ()=>{
  if (polling || preserveCurrentView()) return;
  const before = store;
  const originalRoute = location.hash;
  polling = true;
  try {
    const state = await request("state");
    if (store!==before || location.hash!==originalRoute || preserveCurrentView()) return;
    const changed = JSON.stringify(state)!==JSON.stringify(store) || viewError;
    store=state;
    viewError="";
    if (changed) render();
  } catch (error) {
    if (store!==before || location.hash!==originalRoute || preserveCurrentView()) return;
    if (viewError!==error.message) {viewError=error.message;render();}
  } finally {
    polling=false;
  }
}, 5000);


// Render only evidence already saved by the active engine. No inferred reading status.
async function showStageEvidence(project,stage) {
  const target=document.getElementById("stage-evidence");
  if(!target || !project) return;
  const read=async name=>{
    const f=paths(project).find(x=>x.path.endsWith("/"+name)&&!x.path.startsWith("history/")&&!x.path.startsWith("materials/"));
    if(!f)return null;
    const item=parseJson(await request("file?"+new URLSearchParams({id:project.id,path:f.path})));
    if(!item)throw Error("无法解析 "+name);
    return item;
  };
  const content=[];
  try {
    if(stage==="topic"){
      const candidates=await read("eligible_candidates.json"),winner=await read("winner.json");
      if(candidates)for(const [id,item] of Object.entries(candidates)){
        content.push('<details><summary>'+esc(id)+' · '+esc(item.title||item.candidate?.title||"候选详情")+'</summary>'+structuredReader(item)+'</details>');
      }
      if(winner)content.push('<h3>终选 · '+esc(winner.winner)+'</h3>'+structuredReader(winner.decision));
    }
    if(["plan","writing","voice"].includes(stage)){
      const brief=await read("clean_brief.json"),outline=await read("outline.json");
      if(brief?.research_question)content.push('<p>'+esc(brief.research_question)+'</p>');
      if(outline?.logic_plan)content.push('<details><summary>论证大纲</summary>'+structuredReader(outline.logic_plan)+'</details>');
      if(stage==="plan"&&outline)content.push('<details><summary>完整细纲</summary>'+structuredReader(outline)+'</details>');
      if(stage==="writing"){
        const check=await read("draft_check.json");
        if(check?.stats)content.push('<h3>正文 '+num(check.stats.body_chars)+' 字符 · 引用 '+num(check.stats.references_cited)+' 条</h3><details><summary>分章字数与占比</summary><ul class="list">'+(check.distribution||[]).map(c=>'<li>'+esc(c.chapter)+' · '+num(c.chars)+' 字符 · '+esc(c.ratio_pct)+'%</li>').join("")+'</ul></details>');
        if(check?.warnings?.length)content.push('<details><summary>原引擎提示（'+check.warnings.length+'）</summary>'+structuredReader(check.warnings)+'</details>');
      }
    }
    if(stage==="literature"){
      const matrix=await read("merged_literature.json")||await read("literature_matrix.json");
      if(matrix?.rows?.length)for(const item of matrix.rows){
        const title=item.title||item.metadata?.title||item.source_id||"文献记录";
        content.push('<details><summary>'+esc(title)+' · '+esc(item.journal||"")+' '+esc(item.year||"")+'</summary>'+structuredReader(item)+'</details>');
      }
    }
    if(content.length)target.innerHTML=panel(({plan:"论证与细纲",topic:"候选与终选",literature:"文献矩阵"})[stage]||"研究问题与写作记录",'<div class="panel-body">'+content.join("")+'</div>');
  }catch(e){target.textContent=e.message}
}
