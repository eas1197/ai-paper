"""V14 qualitative manuscript contracts; no promotion to a formal research run."""
import json
import re
from pathlib import Path

from manuscript07 import parse_structure, review
from language07 import style_findings
from runtime import file_lock, load, now, value_hash, verify_locks, write


def catalog(task):
    sources = {r['material_id']: r for r in task['materials']}
    sources.update({r['article_id']: r for r in task['literature']['rows'] if r.get('article_id')})
    theories = task['theories']
    if isinstance(theories, dict):
        theories = theories.get('rows', theories.get('theories', []))
    for row in theories:
        if isinstance(row, dict):
            key = row.get('theory_id') or row.get('id') or ('T_' + value_hash(row)[:20])
            if key:
                sources[key] = row
    return sources


def empirical_headings(task):
    return {f"{number}、{chapter['section']}" for number, chapter in enumerate(task["sections"], 1)
            if chapter["matrix_results"]}


def receive(task, draft):
    """Machine check a single manuscript, never deem it academically accepted."""
    errors = []
    if verify_locks(task['input_files']):
        raise ValueError('冻结研究输入已变化')
    if draft.get('pack_id') != value_hash(task) or not draft.get('authorship'):
        errors.append('稿件必须绑定当前证据包及起草者')
    text = draft['manuscript']
    profile = {'sections': [{'id': str(i), 'title': row['section']}
                            for i, row in enumerate(task['sections'], 1)]}
    if task.get("progressive_structure"):
        profile["progressive"] = True
    sections, structure, counts, abstract_count = parse_structure(text, None, profile, errors)
    limit = task.get('writing_budget', {}).get('max_words')
    if limit is not None and sum(counts.values()) > limit:
        errors.append(f'正文超出本实验冻结篇幅上限 {limit}')
    sources = catalog(task)
    refs = draft.get('references', [])
    refmap = {r['source_id']: r for r in refs}
    if len(refmap) != len(refs) or any(r['source_id'] not in sources or not r.get('entry')
                                     or not r.get('marker') for r in refs):
        errors.append('参考文献未唯一绑定已冻结的材料或文献')
    entries = {r.get('entry') for r in refs}
    if {line.strip() for line in sections.get('参考文献', '').splitlines() if line.strip()} != entries:
        errors.append('参考文献台账与正文不一致')
    assigned_dimensions = {}
    planned_results = empirical_headings(task) if task.get("progressive_structure") else set()
    if task.get("progressive_structure"):
        for number, chapter in enumerate(task["sections"], 1):
            heading = f"{number}、{chapter['section']}"
            assigned_dimensions[heading] = set(chapter["dimension_ids"])
            expected = [section["title"] for section in chapter["subsections"]]
            actual = re.findall(r"^### +(.+?) *$", sections.get(heading, ""), re.MULTILINE)
            if actual != expected:
                errors.append(f"{heading} 分节与已审核任务不一致")
    dimensions = {r['dimension_id']: r for r in task['matrix']['rows']}
    claims = draft.get('claims', [])
    used, ids, covered, empirical_sections = set(), set(), set(), set()
    chapter_coverage = {}
    for claim in claims:
        ident, heading, anchor = claim['claim_id'], claim['section'], claim['text']
        source_ids = claim.get('source_ids', [])
        if not ident or ident in ids or not anchor.strip() or anchor not in sections.get(heading, '') or heading == '参考文献':
            errors.append(f'{ident} 主张无唯一正文定位')
        ids.add(ident)
        if claim.get('claim_type') not in {'direct', 'synthesis', 'inference', 'result'} or not claim.get('scope_limit'):
            errors.append(f'{ident} 缺主张类别或适用边界')
        if not source_ids or any(s not in sources for s in source_ids):
            errors.append(f'{ident} 缺冻结来源')
        for sid in source_ids:
            ref = refmap.get(sid)
            if not ref or ref['marker'] not in anchor:
                errors.append(f'{ident} 引文标记与来源不对应: {sid}')
            used.add(sid)
        if claim['claim_type'] == 'result':
            dim = claim.get('dimension_id')
            row = dimensions.get(dim, {})
            if heading in assigned_dimensions and assigned_dimensions[heading] and dim not in assigned_dimensions[heading]:
                errors.append(f"{ident} 经验发现放入了未分配该维度的章节")
            if assigned_dimensions and heading != "摘要" and heading not in planned_results:
                errors.append(f"{ident} 经验发现超出计划范围")
            evid = {r['material_id'] for r in row.get('evidence', []) if r['relation'] != 'context'}
            if row.get('status') != 'tentative' or not source_ids or not set(source_ids) <= evid:
                errors.append(f'{ident} 实证结果未绑定有证据的矩阵维度')
            else:
                covered.add(dim)
                empirical_sections.add(heading)
                chapter_coverage.setdefault(heading, set()).add(dim)
    reportable = {identifier for identifier, row in dimensions.items() if row["status"] == "tentative"}
    for heading, assigned in assigned_dimensions.items():
        missing = (assigned & reportable) - chapter_coverage.get(heading, set())
        if missing:
            errors.append(f"{heading} 未覆盖分配的经验维度：{'、'.join(sorted(missing))}")
    if not refs or used != set(refmap):
        errors.append('正文引文与参考文献须逐条对应')
    empirical = {'摘要', '五、经验发现', '六、讨论与结论'}
    if task.get("progressive_structure"):
        empirical = {"摘要"} | planned_results
    if not empirical <= empirical_sections:
        errors.append('摘要、经验发现和结论必须绑定实证矩阵')
    if not {r['dimension_id'] for r in task['findings']} <= covered:
        errors.append('未覆盖冻结的主要发现')
    errors.extend(f"第{hit['line']}行 {hit['rule_id']}：{hit['match']}" for hit in style_findings(text))
    subject = {'pack_id': value_hash(task), 'draft': draft}
    return {'status': 'needs_revision' if errors else 'needs_review', 'errors': errors,
            'subject': subject, 'content_sha256': value_hash(subject),
            'section_characters': counts, 'abstract_characters': abstract_count}


REVIEW_CHECKS = (
    'research_question', 'literature', 'framework', 'method', 'evidence',
    'counterexamples', 'claims_and_citations', 'language', 'conclusion',
    'progression_and_coherence', 'narrative_integrity', 'chapter_swap_test',
)

SUBSTANTIVE_REVIEW_QUESTIONS = (
    '1. 全文是否围绕同一个核心问题推进？',
    '2. 各章节之间是否具有真实的逻辑承接？',
    '3. 是否逐一指出前一视角留下的问题，并由下一视角回应，最后统一评述？',
    '4. 理论是否推导出分析维度，经验材料与反例是否支持各维度下的论证及其边界？',
    '5. 定性案例是否同时具有叙事完整性和分析价值？',
    '6. 段落是否存在重复论证、机械衔接或防御性表达？',
    '7. 摘要和结论是否准确回应研究发现？',
    '8. 有先后依赖的章节调换会损失什么？并列章节能否按共同尺度比较并形成综合判断？',
)


def native_receipt(folder):
    """Read real CLI artifacts rather than trusting an asserted invocation ID."""
    folder = Path(folder)
    events = [json.loads(line) for line in (folder / 'events.jsonl').read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    threads = [r['thread_id'] for r in events if r.get('type') == 'thread.started' and r.get('thread_id')]
    if len(threads) != 1 or not any(r.get('type') == 'turn.completed' for r in events):
        raise ValueError('未见完整独立 Codex 调用')
    if any(r.get('type') in {'turn.failed', 'error'} for r in events):
        raise ValueError('Codex 调用失败')
    if load(folder / 'login_status.json') != {'chatgpt': True}:
        raise ValueError('缺原生 ChatGPT 登录检查记录')
    return {'invocation_id': threads[0], 'files': [file_lock(folder / n) for n in
            ('events.jsonl', 'response.json', 'prompt.txt', 'login_status.json')]}


def invocation_receipt(folder, role, request=None):
    path = folder / 'provider_receipt.json'
    if not path.exists():
        return native_receipt(folder)
    from provider_receipts import external_receipt
    record, prompt, response = external_receipt(folder, role)
    if request is not None and (prompt.name != 'request.json' or load(prompt) != request):
        raise ValueError('External request differs from the current task')
    return {'invocation_id': record['invocation_id'], 'model': record['model'],
            'files': [file_lock(p) for p in (path, prompt, response)]}


def independent_review(intake, response, receipt, prior_invocations):
    """Reuse V14 signoff; an independent verdict must bind the current draft."""
    if intake['status'] != 'needs_review':
        raise ValueError('技术门禁未通过，不可登记实质审查通过')
    ident = receipt['invocation_id']
    if not ident or ident in prior_invocations or verify_locks(receipt['files']):
        raise ValueError('审查调用重复或原始记录已变化')
    paths = {Path(r['path']).name: Path(r['path']) for r in receipt['files']}
    anchor = paths.get('provider_receipt.json') or paths['events.jsonl']
    if invocation_receipt(anchor.parent, 'review') != receipt:
        raise ValueError('Incomplete review receipt')
    prompt = paths.get('request.json') or paths['prompt.txt']
    bound = (load(prompt).get('content_sha256') == intake['content_sha256'] if prompt.name == 'request.json'
             else intake['content_sha256'] in prompt.read_text(encoding='utf-8-sig'))
    if load(paths['response.json']) != response or not bound:
        raise ValueError('审查响应或提示与当前稿件不一致')
    if response.get('content_sha256') != intake['content_sha256']:
        raise ValueError('审查未绑定当前稿件')
    checks = response.get('checks', {})
    if set(checks) != set(REVIEW_CHECKS) or any(not isinstance(v, dict) or v.get('status') not in {'pass', 'revise'}
            or not str(v.get('reason', '')).strip() for v in checks.values()):
        raise ValueError('缺逐项实质审查依据')
    verdict = response.get('decision')
    if verdict not in {'accepted', 'revise', 'rejected'} or not str(response.get('assessment', '')).strip():
        raise ValueError('缺审查判断')
    issues = response.get('issues', [])
    if verdict == 'accepted' and (issues or any(v['status'] != 'pass' for v in checks.values())):
        raise ValueError('存在未修问题，不得通过')
    if verdict == 'revise' and (not issues or any(not isinstance(v, dict) or not v.get('location')
            or not v.get('reason') or not v.get('action') for v in issues)):
        raise ValueError('返修必须有定位、原因和具体动作')
    signoff = dict(response, reviewer=receipt.get('model', 'gpt-6.2-sol'), reviewed_at=now()[:10], invocation_id=ident, receipt=receipt)
    if verdict == 'accepted':
        errors = []
        review(intake['subject'], signoff, errors)
        if errors:
            raise ValueError('; '.join(errors))
    return signoff


def obj(properties):
    return {'type': 'object', 'properties': properties, 'required': list(properties), 'additionalProperties': False}


STRING = {'type': 'string'}
def array(items):
    return {'type': 'array', 'items': items}


DRAFT_SCHEMA = obj({'pack_id': STRING, 'authorship': STRING, 'manuscript': STRING,
                    'references': array(obj({'source_id': STRING, 'marker': STRING, 'entry': STRING})),
                    'claims': array(obj({'claim_id': STRING, 'section': STRING, 'text': STRING,
                                         'claim_type': STRING, 'scope_limit': STRING, 'source_ids': array(STRING),
                                         'dimension_id': STRING}))})
REVIEW_SCHEMA = obj({'content_sha256': STRING, 'decision': STRING, 'assessment': STRING,
                     'checks': obj({k: obj({'status': STRING, 'reason': STRING}) for k in REVIEW_CHECKS}),
                     'issues': array(obj({'location': STRING, 'reason': STRING, 'action': STRING}))})


def native_provider(role, request, folder):
    """Use the original separate, ephemeral Codex invocation adapter."""
    from codex_literature import cli_executable, invoke
    folder.mkdir(parents=True, exist_ok=False)
    schema = folder / 'schema.json'
    write(schema, REVIEW_SCHEMA if role == 'review' else DRAFT_SCHEMA)
    instruction = (
        '独立审稿。逐项核对源证据、理论增量、竞争解释、论证和语言；不得为通过而放宽标准。'
        '须逐项核验以下八项实质审查问题并在 checks（含 progression_and_coherence、narrative_integrity、chapter_swap_test）给出实质理由：'
        + ' '.join(SUBSTANTIVE_REVIEW_QUESTIONS)
        + ' 对照完整方案核查分节任务、段落论证功能、章与维度对应。并列比较可交换，须交代共同尺度与综合。'
        ' 核对事件身份、叙事完整性、关键行动及转折所依赖的材料 ID，指出拼接事件、孤立引文、复印同一事件及未明示的事实缺口。'
        ' 对章节预告、作者罗列、大词代替机制、防御式论证和重复结论，定位具体章、节及原句，解释问题并给出可执行修改。'
        '仅全部实质检查通过时 accepted；否则 revise（给出具体定位和动作，location 保留稿件二级标题全称）或 rejected。'
        if role == 'review' else
        '依据冻结材料和原语言规则撰写完整定性论文；严格落实七项写作原则：'
        '1.全文与段落层层递进而非章节拼接；2.文献综述按解释路径递进，每篇文献承担明确论证功能且原则上置于最关键位置只出现一次；'
        '3.严格区分各章节功能不提前越位；4.依据经验分析组织各节，完整交代关键事件后展开解释，采用阶段性时间表达；'
        '5.围绕对象命题与机制推进，避免“某某学者认为”领句（经典理论家例外）；6.不用防御性自我反驳，将适用范围融入判断本身；'
        '7.结论采用总起段加若干简短结论及解释段。正文采用任务所列标题及顺序，'
        '摘要和结果、结论绑定真实矩阵。提供逐条主张及来源定位台账，不得虚构。'
        '若有返修任务，按其逐项修改整个稿件，不得改变冻结结论与证据强度。'
    )
    if role == "draft":
        instruction += (" 二级标题用阿拉伯数字加顿号，三级标题使用计划的分节标题。"
                        if request["task"].get("progressive_structure") else "章节依次用中文数字加顿号。")
    if request.get("chapter_only"):
        instruction = (
            "只起草 chapter_only 指定的正文一章，使用 chapter_number 编号及经审分节。"
            "沿用前章已成立认识和引注台账，提供本章逐条主张、引用定位及章节正文。"
            "按已审章节 functions 和分节段落任务落实下列规则。问题提出从真实现象引出问题和价值，"
            "不预告章节或提前宣告发现。综述以学术命题起句，普通作者用括号引注，经典观点可直接讨论，"
            "每次重复引文须有新增用途。理论框架具体说明命题、情境、成立条件和中间推演。"
            "经验分析保留事实与推断之别，按材料交代处境、行动、互动、转折与结果，缺失如实记录，"
            "不得拼接多人的经历。允许同一事件承担不同章节用途，保留事件身份且不重复计数。"
            "用反例限制解释，避免防御式自我反驳。结论先回答核心问题，再分段解释实际发现并与文献对话。"
            "应用 task.language_texts 及 task.writing_requirements。"
            "避免复述前章论证。按同一 JSON 稿件合同返回，并绑定 task.pack_id。"
        )
    elif request.get("abstract_only"):
        instruction = (
            "依据已保存的 chapter_drafts 拟定论文标题、摘要及关键词。manuscript 只返回一级标题和摘要节。"
            "返回摘要中的主张及引文台账；沿用章节已有标记和条目。不得重写章节或返回参考文献节。"
            "使用 task.pack_id。"
        )
    instruction += (
        " 按 task.writing_requirements 的正反例与段落规范检查语体。"
        "结合上下文判断抽象名词、口语、句子嵌套、主体和承接，保留必要术语、证据细节与结论强度。"
        "审查时在现有语言或论证检查内定位问题并给出等义修改建议。"
    )
    prompt = instruction + '\n' + json.dumps(request, ensure_ascii=False)
    code = invoke(cli_executable(), folder, prompt, schema, timeout=1800, model='gpt-6.2-sol')
    if code != 0:
        raise RuntimeError(f'Codex {role} 退出码 {code}；保存原始日志')
    response = load(folder / 'response.json')
    return response, native_receipt(folder)


def external_file_provider(role, request, folder):
    """Pause with exact request.json and consume a verified external_agent provider receipt."""
    folder = Path(folder)
    if (folder / 'provider_receipt.json').is_file():
        receipt = invocation_receipt(folder, role, request)
        return load(folder / 'response.json'), receipt
    folder.mkdir(parents=True, exist_ok=True)
    req_path = folder / 'request.json'
    if not req_path.is_file() or load(req_path) != request:
        write(req_path, request)
    raise RuntimeError(f'awaiting_external_agent:{role}:{folder}')


def author_context(task):
    from s08_inputs07 import ROOT
    return {**task, 'pack_id': value_hash(task), 'source_catalog': catalog(task), 'language_texts': {
        name: (ROOT / rec['path']).read_text(encoding='utf-8-sig')
        for name, rec in task['language_style']['resources'].items() if name != 'profile'}}


def archive_incomplete(path):
    if path.exists():
        suffix = sum(1 for archived in path.parent.glob(f"failed_{path.name}_*")) + 1
        path.rename(path.with_name(f"failed_{path.name}_{suffix:03d}"))


def draft_chapters(provider, context, folder, used):
    """Keep chapter requests separate and pass earlier reasoning and references forward."""
    chapters = []
    for number, chapter in enumerate(context["sections"], 1):
        path = folder / f"chapter_{number:03d}"
        request = {"task": context, "chapter_only": chapter, "chapter_number": number,
                   "prior_chapters": chapters}
        saved = path / "chapter_receipt.json"
        if saved.is_file():
            if load(path / "chapter_request.json") != request:
                raise ValueError("Saved chapter request changed")
            draft, receipt = load(path / "response.json"), load(saved)
        else:
            if not (path / "provider_receipt.json").is_file():
                archive_incomplete(path)
            draft, receipt = provider("draft", request, path)
        ident = receipt["invocation_id"]
        if (not ident or ident in used or verify_locks(receipt["files"])
                or invocation_receipt(path, "draft", request) != receipt
                or load(path / "response.json") != draft):
            raise ValueError("Chapter draft receipt is missing, changed or reused")
        write(path / "chapter_request.json", request)
        write(path / "chapter_receipt.json", receipt)
        used.add(ident)
        chapters.append({"chapter": chapter["section"], "draft": draft, "invocation_id": ident})
    return chapters


def assemble_chapters(task, abstract, chapters):
    """Join the saved chapter responses in reviewed order, retaining their prose."""
    expected = [f"{index}、{chapter['section']}" for index, chapter in enumerate(task["sections"], 1)]
    if len(chapters) != len(expected):
        raise ValueError("Saved chapters do not cover the reviewed plan")
    abstract_text = abstract["manuscript"].strip()
    if not abstract_text.startswith("# ") or re.findall(r"^## (.+)$", abstract_text, re.MULTILINE) != ["摘要"]:
        raise ValueError("The abstract response must contain only the title and abstract")
    references, markers, claims = {}, {}, []
    parts = [abstract_text]
    for heading, chapter in zip(expected, chapters):
        body = chapter["manuscript"].strip()
        if (not body.startswith(f"## {heading}\n")
                or re.findall(r"^#{1,2} (.+)$", body, re.MULTILINE) != [heading]):
            raise ValueError(f"Chapter response must contain exactly the reviewed chapter: {heading}")
        parts.append(body)
    for heading, response in zip(["摘要", *expected], [abstract, *chapters]):
        if response["pack_id"] != value_hash(task):
            raise ValueError("Chapter response belongs to another evidence pack")
        for item in response["references"]:
            key, marker = item["source_id"], item["marker"]
            if (key in references and references[key] != item
                    or marker in markers and markers[marker] != key):
                raise ValueError("Incompatible citations across saved chapters")
            references[key] = item
            markers[marker] = key
        for claim in response["claims"]:
            if claim["section"] != heading:
                raise ValueError(f"Claim outside its saved chapter: {heading}")
            claims.append(dict(claim, claim_id=f"C{len(claims) + 1:04d}"))
    parts.append("## 参考文献\n" + "\n".join(item["entry"] for item in references.values()))
    return dict(abstract, manuscript="\n\n".join(parts) + "\n",
                references=list(references.values()), claims=claims)


def revision_delta(previous, draft, requirements):
    """Bind full-draft revisions to their approved locations and record the actual changes."""
    def fragments(text):
        parts = re.split(r"^## (.+)\n", text, flags=re.MULTILINE)
        return {"标题": parts[0], **dict(zip(parts[1::2], parts[2::2]))}

    old = fragments(previous["manuscript"])
    new = fragments(draft["manuscript"])
    changed = sorted(key for key in old.keys() | new.keys() if old.get(key) != new.get(key))
    issues = requirements.get("independent_review")
    if issues:
        allowed = {heading for heading in old if any(heading in item["location"] for item in issues)}
        if not allowed or set(changed) - allowed:
            raise ValueError("Revision changed prose outside the sections identified by independent review")
    return {"sections": changed, "before_sha256": value_hash(previous), "after_sha256": value_hash(draft),
            "requirements": requirements}


def run_loop(task, work, provider=native_provider, context=None):
    """One initial draft plus at most two corrections; never accept on machine checks alone."""
    work = Path(work)
    if work.exists():
        saved = load(work / "qualitative_gate.json")
        awaiting = str((saved.get("feedback") or {}).get("error", "")).startswith("awaiting_external_agent:")
        if (saved["status"] != "blocked" or (saved["history"] and not awaiting) or load(work / "writing_task.json") != task
                or task.get("reviewed_writing_plan", {}).get("plan_contract") != "progressive_v2"):
            raise ValueError("Only an interrupted initial chapter draft may resume in place")
    else:
        work.mkdir(parents=True)
        write(work / 'writing_task.json', task)
    context = author_context(task) if context is None else context
    used = set(task.get('prior_invocations', [])) | {task.get('matrix_review', {}).get('invocation_id')}
    history, previous, feedback = [], None, None
    final_status = 'needs_review'
    revisions = task.get('writing_budget', {}).get('revisions', 2)
    if type(revisions) is not int or not 0 <= revisions <= 2:
        raise ValueError('定性返修预算超出原研究规则')
    try:
        for number in range(1, 2 + revisions):
            folder = work / f'attempt_{number:03d}'
            folder.mkdir(exist_ok=True)
            request = {'task': context, 'previous_draft': previous, 'revision_requirements': feedback}
            chapter_drafts = []
            if not previous and task.get("reviewed_writing_plan", {}).get("plan_contract") == "progressive_v2":
                chapter_drafts = draft_chapters(provider, context, folder, used)
                request.update(chapter_drafts=chapter_drafts, abstract_only=True)
            if not (folder / 'author/provider_receipt.json').is_file():
                archive_incomplete(folder / 'author')
            draft, author_receipt = provider('draft', request, folder / 'author')
            ident = author_receipt['invocation_id']
            if (not ident or ident in used or verify_locks(author_receipt['files'])
                    or invocation_receipt(folder / 'author', 'draft', request) != author_receipt
                    or load(folder / 'author/response.json') != draft):
                raise ValueError('起草调用重复或凭证已变化')
            used.add(ident)
            if chapter_drafts:
                draft = assemble_chapters(task, draft, [chapter['draft'] for chapter in chapter_drafts])
                write(folder / 'assembled_draft.json', draft)
            if previous is not None and task.get("reviewed_writing_plan", {}).get("plan_contract") == "progressive_v2":
                write(folder / "revision_delta.json", revision_delta(previous, draft, feedback))
            intake = receive(task, draft)
            if previous is not None and draft['manuscript'] == previous['manuscript']:
                intake['errors'].append('返修稿未实际修改正文')
                intake['status'] = 'needs_revision'
            write(folder / 'intake.json', intake)
            write(folder / 'author_receipt.json', author_receipt)
            (folder / 'manuscript.md').write_text(draft['manuscript'], encoding='utf-8')
            row = {'attempt': number, 'intake': intake['status'], 'author_invocation': ident,
                   'chapter_invocations': [chapter['invocation_id'] for chapter in chapter_drafts]}
            history.append(row)
            previous = draft
            if intake['errors']:
                feedback = {'machine_errors': intake['errors']}
            else:
                request = {'task': context, 'draft': draft, 'content_sha256': intake['content_sha256']}
                response, receipt = provider('review', request, folder / 'reviewer')
                if any(Path(item['path']).name == 'provider_receipt.json' for item in receipt['files']):
                    if invocation_receipt(folder / 'reviewer', 'review', request) != receipt:
                        raise ValueError('External review request differs from the current task')
                signoff = independent_review(intake, response, receipt, used)
                used.add(signoff['invocation_id'])
                write(folder / 'quality_review.json', signoff)
                row.update(review=signoff['decision'], review_invocation=signoff['invocation_id'])
                if signoff['decision'] == 'accepted':
                    final_status = 'passed'
                    feedback = None
                    break
                if signoff['decision'] == 'rejected':
                    final_status = 'rejected'
                    break
                feedback = {'independent_review': signoff['issues']}
            write(work / 'checkpoint.json', {'status': 'needs_revision', 'history': history, 'feedback': feedback})
        else:
            final_status = 'needs_revision'
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        final_status = 'blocked'
        feedback = {'error': str(exc)}
    report = {'status': final_status, 'scope': task.get('scope', 'experimental'), 'formal_eligible': False,
              'pack_id': value_hash(task), 'history': history, 'feedback': feedback,
              'business_quality_automatic': False, 'submission_enabled': False,
              'output_files': [file_lock(p) for p in sorted(work.rglob('*')) if p.is_file() and p != work / 'qualitative_gate.json']}
    write(work / 'qualitative_gate.json', report)
    return {**report, 'attempt_path': str(work)}


def publish_current(work):
    work = Path(work).resolve()
    write(work.parent / 'current_qualitative.json', {'attempt': work.name,
                                                    'gate': file_lock(work / 'qualitative_gate.json')})


def validate_delivery(work):
    work = Path(work).resolve()
    current = load(work.parent / 'current_qualitative.json')
    if current['attempt'] != work.name or current['gate'] != file_lock(work / 'qualitative_gate.json'):
        raise ValueError('只允许当前有效的定性稿件')
    if work.name.startswith('attempt_') and any(p.is_dir() and p.name > work.name for p in work.parent.glob('attempt_*')):
        raise ValueError('已有更新尝试，旧稿交付失效')
    report = load(work / 'qualitative_gate.json')
    task = load(work / 'writing_task.json')
    if report['pack_id'] != value_hash(task) or verify_locks(task['input_files'] + report['output_files']):
        raise ValueError('定性论文证据或产物已变化')
    if task.get("reviewed_writing_plan", {}).get("plan_contract") == "progressive_v2" and task.get("analysis_directory"):
        from question_binding import require_current_theory

        directory = Path(task["analysis_directory"])
        require_current_theory(directory.parent.parent, directory)
    if report['status'] != 'passed':
        return report
    if not report['history'] or report['history'][-1].get('review') != 'accepted':
        raise ValueError('缺最终独立通过记录')
    latest = report['history'][-1]
    folder = work / f"attempt_{latest['attempt']:03d}"
    progressive = task.get("reviewed_writing_plan", {}).get("plan_contract") == "progressive_v2"
    first = work / "attempt_001"
    if progressive and (first / "assembled_draft.json").is_file():
        chapter_count = len(task["sections"])
        first_row = report["history"][0]
        if len(first_row.get("chapter_invocations", [])) != chapter_count:
            raise ValueError("Missing saved chapter invocation history")
        expected_dirs = [f"chapter_{index:03d}" for index in range(1, chapter_count + 1)]
        if sorted(path.name for path in first.glob("chapter_*")) != expected_dirs:
            raise ValueError("Saved chapter directories differ from the reviewed plan")
        saved_chapters = []
        context = load(first / expected_dirs[0] / "chapter_request.json")["task"]
        for index, (name, ident) in enumerate(zip(expected_dirs, first_row["chapter_invocations"]), 1):
            chapter_dir = first / name
            chapter = context["sections"][index - 1]
            expected_request = {"task": context, "chapter_only": chapter, "chapter_number": index,
                                "prior_chapters": saved_chapters}
            if (chapter != task["sections"][index - 1]
                    or expected_request != load(chapter_dir / "chapter_request.json")
                    or invocation_receipt(chapter_dir, "draft", expected_request) !=
                    load(chapter_dir / "chapter_receipt.json")):
                raise ValueError("Saved chapter request or receipt differs from the reviewed plan")
            saved_chapters.append({"chapter": chapter["section"], "draft": load(chapter_dir / "response.json"),
                                   "invocation_id": ident})
        rebuilt = assemble_chapters(task, load(first / "author/response.json"),
                                   [item["draft"] for item in saved_chapters])
        if rebuilt != load(first / "assembled_draft.json"):
            raise ValueError("Assembled text differs from the saved chapter responses")
    elif progressive:
        raise ValueError("Missing evidence of programmatic chapter assembly")
    draft = load(folder / ('assembled_draft.json' if progressive and folder == first else 'author/response.json'))
    intake = receive(task, draft)
    if intake != load(folder / 'intake.json') or draft['manuscript'] != (folder / 'manuscript.md').read_text(encoding='utf-8'):
        raise ValueError('最终稿件与技术门禁记录不一致')
    prior = set(task.get('prior_invocations', [])) | {task.get('matrix_review', {}).get('invocation_id')}
    previous_draft = None
    previous_feedback = None
    for row in report['history']:
        attempt = work / f"attempt_{row['attempt']:03d}"
        if progressive:
            current_draft = load(attempt / ('assembled_draft.json' if attempt == first else 'author/response.json'))
            if previous_draft is not None and load(attempt / "revision_delta.json") != revision_delta(
                    previous_draft, current_draft, previous_feedback):
                raise ValueError("Revision differs from the authorized text changes")
            previous_draft = current_draft
            previous_intake = load(attempt / "intake.json")
            previous_feedback = ({"machine_errors": previous_intake["errors"]} if previous_intake["errors"] else
                                 {"independent_review": load(attempt / "quality_review.json")["issues"]})
        for index, ident in enumerate(row.get("chapter_invocations", []), 1):
            if (ident in prior or invocation_receipt(attempt / f"chapter_{index:03d}", "draft")["invocation_id"]
                    != ident):
                raise ValueError("Chapter invocation changed or reused")
            prior.add(ident)
        for field, role, subdir in (('author_invocation', 'draft', 'author'),
                                    ('review_invocation', 'review', 'reviewer')):
            if row.get(field) and invocation_receipt(attempt / subdir, role)['invocation_id'] != row[field]:
                raise ValueError('Invocation differs from the attempt history')
            ident = row.get(field)
            if ident and not (row == latest and field == 'review_invocation'):
                if ident in prior:
                    raise ValueError('独立调用重复')
                prior.add(ident)
    response = load(folder / 'reviewer/response.json')
    signoff = load(folder / 'quality_review.json')
    receipt = invocation_receipt(folder / 'reviewer', 'review')
    check = independent_review(intake, response, receipt, prior)
    # Validation may occur after the review date; preserve the original date.
    check['reviewed_at'] = signoff['reviewed_at']
    if check != signoff or signoff['decision'] != 'accepted':
        raise ValueError('最终独立审查与稿件不一致')
    return report


def export_delivery(work):
    report = validate_delivery(work)
    if report['status'] != 'passed':
        raise ValueError('未通过独立审查，不得交付论文')
    final = Path(work) / f"attempt_{report['history'][-1]['attempt']:03d}"
    return {'status': 'passed', 'destination': ('formal_candidate_single_delivery'
                                                  if report['scope'] == 'formal_candidate'
                                                  else 'experimental_single_delivery'), 'scope': report['scope'],
            'formal_eligible': False, 'submission_enabled': False,
            'files': {name: str(final / name) for name in ('manuscript.md', 'intake.json', 'quality_review.json')}}
