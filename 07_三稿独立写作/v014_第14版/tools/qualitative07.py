"""V14 qualitative manuscript contracts; no promotion to a formal research run."""
import json
import re
from pathlib import Path

from manuscript07 import _strip_outer_parens, citation_marker_matches, parse_structure, review
from length07 import length_report, revision_lengths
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
            if heading == '摘要':
                # Abstract uses background provenance binding; inline citations are optional.
                if ref and citation_marker_matches(ref['marker'], anchor):
                    used.add(sid)
            else:
                if not ref or not citation_marker_matches(ref['marker'], anchor):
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
        empirical = {"摘要"} | {h for h in planned_results if not assigned_dimensions.get(h) or (assigned_dimensions[h] & reportable)}
    if not empirical <= empirical_sections:
        errors.append('摘要、经验发现和结论必须绑定实证矩阵')
    if not {r['dimension_id'] for r in task['findings']} <= covered:
        errors.append('未覆盖冻结的主要发现')
    language_observations = style_findings(text)
    if "research_findings" not in task:
        errors.extend(f"第{hit['line']}行 {hit['rule_id']}：{hit['match']}" for hit in language_observations)
    length = length_report(counts, task["length_plan"]) if "length_plan" in task else None
    if length and task["length_plan"]["enforced"] and not length["within_range"]:
        errors.append("有效正文总量偏离已确认范围，须结合缺失论证定位返修")
    subject = {'pack_id': value_hash(task), 'draft': draft}
    return {'status': 'needs_revision' if errors else 'needs_review', 'errors': errors,
            'subject': subject, 'content_sha256': value_hash(subject),
            'section_characters': counts, 'abstract_characters': abstract_count,
            **({'language_observations': language_observations} if 'research_findings' in task else {}),
            **({"length_report": length} if length else {})}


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


CLAIM_TYPE = {'type': 'string', 'enum': ['direct', 'synthesis', 'inference', 'result']}
DRAFT_SCHEMA = obj({'pack_id': STRING, 'authorship': STRING, 'manuscript': STRING,
                    'references': array(obj({'source_id': STRING, 'marker': STRING, 'entry': STRING})),
                    'claims': array(obj({'claim_id': STRING, 'section': STRING, 'text': STRING,
                                         'claim_type': CLAIM_TYPE, 'scope_limit': STRING, 'source_ids': array(STRING),
                                         'dimension_id': STRING}))})
REVIEW_SCHEMA = obj({'content_sha256': STRING, 'decision': STRING, 'assessment': STRING,
                     'checks': obj({k: obj({'status': STRING, 'reason': STRING}) for k in REVIEW_CHECKS}),
                     'issues': array(obj({'location': STRING, 'reason': STRING, 'action': STRING}))})


def abstract_request(task):
    """Use the locked guidance for a synthesis of already completed chapters."""
    requirements = task.get("writing_requirements", "")
    if not requirements.startswith(("# 学术写作原则 v2\n", "# 学术写作原则 v3\n")):
        return task
    abstract = requirements.split("## 摘要\n", 1)[1].strip()
    return {"pack_id": task["pack_id"], "research_question": task["research_question"],
            "writing_requirements": requirements.splitlines()[0] + "\n\n## 摘要\n" + abstract}


def abstract_synthesis_request(context, *, method, findings, significance):
    """Build an abstract request from substantive summaries, with provenance kept by the caller."""
    return {"task": abstract_request(context), "abstract_only": True,
            "abstract_content": {"method": method, "findings": findings, "significance": significance}}


def abstract_chapters_request(context, chapter_drafts):
    """Build an abstract request from completed chapter texts with background-only binding hints."""
    cleaned_chapters = [
        {"chapter": item["chapter"], "manuscript": item["draft"]["manuscript"]}
        for item in chapter_drafts
    ]
    payload = {"task": abstract_request(context), "abstract_only": True,
               "chapter_drafts": cleaned_chapters}
    bindings = []
    for row in context.get("matrix", {}).get("rows", []):
        if row.get("status") != "tentative":
            continue
        evid = [item["material_id"] for item in row.get("evidence", []) if item.get("relation") != "context"]
        if evid:
            bindings.append({
                "dimension_id": row["dimension_id"],
                "finding": _clean_author_prose(row.get("conclusion", "")),
                "evidence_source_ids": evid,
            })
    if bindings:
        payload["claim_binding_catalog"] = bindings
    return payload


def model_instruction(role, request):
    if role == "review":
        return (
            "判断稿件的核心解释能否由冻结研究支持。定位改变理解的论证、叙事、引证或表达缺陷，"
            "给出可执行的局部修改。按 task.writing_requirements 判断普通引文的内容领句、重复及摘要的学术概括。分别评议 checks 中的各项；并列章检查比较及综合。"
            "若有 revision_focus，先核对其完成情况及跨章影响。"
            "裁决 accepted、revise 或 rejected，意见 location 使用原二级标题。"
        )
    if request.get("abstract_only"):
        if "abstract_content" in request:
            return (
                "依据 abstract_content 写约300—450字的学术摘要。完整覆盖课题范围、研究问题、资料与方法、主要发现及理论意义，将相关机制合并解释。"
                "摘要正文不得夹带文献或媒体括注，不得出现内部材料编号、来源 ID 或 D1–D4 维度编号。"
                "manuscript 只写一级题名、二级摘要，并在摘要末行严格以“关键词：”开头列4—6个关键词（以分号分隔）。沿用 task.pack_id。"
            )
        return (
            "从已完成各章提炼题名，并按 task.writing_requirements 写约300—450字的连贯学术摘要，完整交代课题范围与研究问题、资料与方法、主要发现及理论意义。"
            "摘要正文（manuscript）不得夹带文献或媒体括注，不得出现内部材料编号、来源 ID 或 D1–D4 维度编号。"
            "manuscript 包含一级题名及二级摘要，并在摘要末行严格以“关键词：”开头列4—6个关键词（以分号分隔）。"
            "后台 JSON 绑定 task.pack_id：references 留空列表 []；若提供 claim_binding_catalog，将摘要核心发现原句写入 claims（section 填“摘要”，claim_type 填 result，按表绑定对应 dimension_id 与 source_ids 供后台追溯）。"
        )
    if request.get("chapter_only"):
        scope = (
            "只写 chapter_only 指定的一章。唯一二级标题严格使用 chapter_only.heading（若无则用章节序号与 section 组合），"
            "原分节题用 ###，不得增删或改写分节标题。"
            "严格继承全文主线与本章详细细纲推进论证，在材料支持的范围内直接展开判断，减少反复自我辩护，必要限定放在影响判断的位置。"
            "用学术而自然的中文写作，普通文献以内容领句、出处随论述标注，经典理论介绍和必要理论对话可直接提作者。"
            "正文不得出现 D1–D4 维度编号、内部材料编号或编码核查口吻。"
            "结合 development_tasks 与篇幅计划，承接前章已成立的解释。"
        )
    elif request.get("section_revision"):
        scope = (
            "只返回 section_revision 所列章节，沿用原标题和分节结构，继承全文论证主线与本章细纲。"
            "在材料支持的范围内直接展开判断和论证，减少反复自我辩护，必要限定放在影响判断的位置。"
            "用学术而自然的中文写作，普通文献以内容领句、出处随论述标注，经典理论介绍和必要理论对话可直接提作者。"
            "正文不得出现 D1–D4 维度编号、内部材料编号或编码核查口吻。"
            "解决已定位缺陷，保留其他有效论证及证据强度。"
        )
    else:
        scope = (
            "完成写作任务指定的正文，沿用已审章节标题、论证关系及篇幅安排。"
            "在材料支持的范围内直接展开判断和论证，减少反复自我辩护，必要限定放在影响判断的位置。"
            "用学术而自然的中文写作，普通文献以内容领句、出处随论述标注，经典理论介绍和必要理论对话可直接提作者。"
            "正文不得出现 D1–D4 维度编号、内部材料编号或编码核查口吻。"
        )
    return scope + (
        "依据已冻结的研究认识写成论文。用材料或文献推进解释，在实际影响推论处交代限定。"
        "JSON 绑定 task.pack_id。claims 只登记有冻结文献、理论或经验材料支撑的句子（source_ids 不得为空）；"
        "claims.text 复制正文中的原句及引注；section 必须与所属完整二级标题完全一致；"
        "source_ids 对应原句引用，references 保留同一来源已分配的规范标记（如“作者，年份”）和著录（经典理论对话在正文可使用“作者（年份）”叙事引注）。"
        "每个不同的 source_id 必须分配全篇唯一的 marker；同一帖子、报道或作者拆分出的不同材料须在 marker 中区分（如加注正文/回复、分段名或 a/b），不得多个 source_id 共用同一个 marker。"
        "仅 status 为 tentative 的矩阵维度结论使用 claim_type='result' 并绑定对应非背景材料；status 为 unresolved 的维度或一般材料叙述使用 direct/synthesis。"
    )


def native_provider(role, request, folder):
    """Use the original separate, ephemeral Codex invocation adapter."""
    from codex_literature import cli_executable, invoke
    from call_usage import enforce
    enforce(folder)
    folder.mkdir(parents=True, exist_ok=False)
    schema = folder / 'schema.json'
    write(schema, REVIEW_SCHEMA if role == 'review' else DRAFT_SCHEMA)
    prompt = model_instruction(role, request) + '\n' + json.dumps(request, ensure_ascii=False)
    code = invoke(cli_executable(), folder, prompt, schema, timeout=1800, model='gpt-6.2-sol',
                  purpose='manuscript_' + role, web=False)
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
    (folder / "model_instruction.txt").write_text(model_instruction(role, request), encoding="utf-8")
    req_path = folder / 'request.json'
    if not req_path.is_file() or load(req_path) != request:
        write(req_path, request)
    raise RuntimeError(f'awaiting_external_agent:{role}:{folder}')


def author_context(task):
    from s08_inputs07 import ROOT
    if "research_findings" in task:
        return {**task, "pack_id": value_hash(task), "source_catalog": catalog(task)}
    return {**task, 'pack_id': value_hash(task), 'source_catalog': catalog(task), 'language_texts': {
        name: (ROOT / rec['path']).read_text(encoding='utf-8-sig')
        for name, rec in task['language_style']['resources'].items() if name != 'profile'}}


def archive_incomplete(path):
    if path.exists():
        suffix = sum(1 for archived in path.parent.glob(f"failed_{path.name}_*")) + 1
        path.rename(path.with_name(f"failed_{path.name}_{suffix:03d}"))


_DIM_RANGE_RE = re.compile(r"(?<![A-Za-z0-9])D\d+\s*[–—\-至到~]\s*D\d+(?![A-Za-z0-9])")
_DIM_TAG_RE = re.compile(r"(?<![A-Za-z0-9])D\d+(?![A-Za-z0-9])")
_INTERNAL_ID_RE = re.compile(r"(?<![0-9A-Za-z_])(?:A_[0-9a-f]{24}|T_[0-9a-f]{20}|[0-9a-f]{16})(?![0-9A-Za-z_])")


def _clean_author_prose(value):
    """Strip internal dimension/material IDs from outline prose while preserving argument logic."""
    if not isinstance(value, str):
        return value
    cleaned = _DIM_RANGE_RE.sub("各核心维度", value)
    cleaned = re.sub(r"合并\s*D\d+\s*与\s*D\d+", "整合两项核心维度", cleaned)
    cleaned = re.sub(r"(?<![A-Za-z0-9])D\d+\s*与\s*D\d+(?![A-Za-z0-9])", "两项核心维度", cleaned)
    cleaned = re.sub(r"(?<![A-Za-z0-9])D\d+（([^）]+)）", r"\1", cleaned)
    cleaned = _DIM_TAG_RE.sub("", cleaned)
    cleaned = _INTERNAL_ID_RE.sub("", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


def _compact_source_entry(sid, item):
    """Keep only citation and substantive reading fields needed by the author."""
    if not isinstance(item, dict):
        return item
    if sid.startswith("T_") or "theory_id" in item or "core_argument" in item:
        keys = ("theory_id", "id", "author", "authors", "year", "title", "work", "name",
                "core_argument", "summary", "relevance", "citation", "locator")
    elif "journal" in item or "article_id" in item:
        keys = ("article_id", "authors", "year", "title", "journal", "doi",
                "abstract_summary", "abstract_excerpt", "abstract_locator")
    elif "material_id" in item:
        keys = ("material_id", "title", "source", "publisher", "date", "event_id", "event_name",
                "summary", "content", "excerpt", "excerpts", "locator", "category", "layer")
    else:
        drop = {"sha256", "abstract_hash", "excerpt_sha256", "provenance", "observation_id",
                "metadata_event_id", "abstract_event_id", "url", "metadata_url", "abstract_url",
                "searched_at", "batch", "analysis_status", "excerpt_visible_in_logged_result"}
        return {k: v for k, v in item.items() if k not in drop and v not in (None, "", [])}
    compact = {k: item[k] for k in keys if k in item and item[k] not in (None, "", [])}
    return compact or item


def _compact_core_reading(note):
    """Preserve substantive reading notes and verified page locators without internal flags."""
    if not isinstance(note, dict):
        return note
    result = {
        field: _clean_author_prose(note[field])
        for field in ("question", "explanation", "finding", "conditions", "boundary")
        if note.get(field)
    }
    claims = []
    for item in note.get("claims", []):
        if isinstance(item, dict) and item.get("claim"):
            entry = {"claim": _clean_author_prose(item["claim"])}
            if item.get("locator"):
                entry["locator"] = item["locator"]
            claims.append(entry)
    if claims:
        result["claims"] = claims
    return result


_PRESERVE_ID_KEYS = {
    "dimension_id", "dimension_ids", "material_id", "material_ids",
    "source_id", "source_ids", "counterexample_ids", "theory_source_ids",
    "article_id", "theory_id", "id",
}


def _clean_author_value(value):
    """Recursively strip internal D-tags/IDs from prose fields while keeping binding IDs intact."""
    if isinstance(value, str):
        return _clean_author_prose(value)
    if isinstance(value, list):
        return [_clean_author_value(item) for item in value]
    if isinstance(value, dict):
        return {
            key: val if key in _PRESERVE_ID_KEYS else _clean_author_value(val)
            for key, val in value.items()
        }
    return value


def _clean_research_findings(items, matrix_rows=None):
    """Clean author-facing explanations in research_findings while preserving backend bindings."""
    status_by_dim = {
        row["dimension_id"]: row.get("status")
        for row in (matrix_rows or [])
        if isinstance(row, dict) and row.get("dimension_id")
    }
    cleaned = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        entry = {}
        if item.get("explanation"):
            entry["explanation"] = _clean_author_prose(item["explanation"])
        if item.get("bindings"):
            bindings = []
            for b in item["bindings"]:
                if isinstance(b, dict) and b.get("dimension_id") in status_by_dim and "matrix_status" not in b:
                    bindings.append({**b, "matrix_status": status_by_dim[b["dimension_id"]]})
                else:
                    bindings.append(b)
            entry["bindings"] = bindings
        for key, val in item.items():
            if key not in ("explanation", "bindings") and val not in (None, "", []):
                entry[key] = val if key in _PRESERVE_ID_KEYS else _clean_author_value(val)
        if entry:
            cleaned.append(entry)
    return cleaned


def _author_chapter_outline(chapter, number):
    """Project full reviewed chapter outline for v3 authors with explicit heading and clean prose."""
    heading = f"{number}、{chapter['section']}"
    projected = {
        "heading": heading,
        **{key: chapter[key] for key in ("id", "title", "section", "functions", "matrix_results") if key in chapter},
    }
    for key in ("contribution", "question", "prior_understanding", "argument", "bridge", "task"):
        if chapter.get(key):
            projected[key] = _clean_author_prose(chapter[key])
    if chapter.get("development_tasks"):
        projected["development_tasks"] = _clean_author_value(chapter["development_tasks"])
    subsections = []
    for section in chapter.get("subsections", []):
        sub = {"title": section["title"], "source_ids": list(section.get("source_ids", []))}
        for key in ("question", "prior_understanding", "argument", "bridge"):
            if section.get(key):
                sub[key] = _clean_author_prose(section[key])
        if section.get("paragraphs"):
            sub["paragraphs"] = [_clean_author_prose(p) for p in section["paragraphs"]]
        subsections.append(sub)
    projected["subsections"] = subsections
    return projected


def _author_review_paths(paths):
    """Project literature review paths with clean progression logic for v3 authors."""
    projected = []
    for path in paths:
        item = {}
        for key in ("question", "transition", "explanation", "open_question"):
            if path.get(key):
                item[key] = _clean_author_prose(path[key])
        if path.get("source_ids"):
            item["source_ids"] = list(path["source_ids"])
        units = []
        for unit in path.get("argument_units", []):
            if not isinstance(unit, dict):
                continue
            entry = {}
            for key in ("claim", "relation", "new_understanding"):
                if unit.get(key):
                    entry[key] = _clean_author_prose(unit[key])
            if unit.get("source_ids"):
                entry["source_ids"] = list(unit["source_ids"])
            if entry:
                units.append(entry)
        if units:
            item["argument_units"] = units
        projected.append(item)
    return projected


def chapter_request(context, chapter, number, prior, *, legacy=False):
    if legacy or not context.get("progressive_structure") or "answer_strategy" not in context.get("reviewed_writing_plan", {}):
        return {"task": context, "chapter_only": chapter, "chapter_number": number,
                "prior_chapters": prior}
    plan = context["reviewed_writing_plan"]
    dimensions = set(chapter.get("dimension_ids", []))
    rows = [row for row in context["matrix"]["rows"]
            if row["dimension_id"] in dimensions or chapter["id"] == "conclusion"]
    source_ids = {source for section in chapter["subsections"] for source in section["source_ids"]}
    for row in rows:
        source_ids.update(item["material_id"] for item in row["evidence"])
        source_ids.update(row.get("theory_source_ids", []))
    selected = {key: value for key, value in context["source_catalog"].items() if key in source_ids}
    shared = {key: context[key] for key in
              ("pack_id", "research_question", "design", "writing_requirements", "language_texts",
               "writing_budget") if key in context}
    requirements = shared.get("writing_requirements", "")
    if requirements.startswith(("# 学术写作原则 v2\n", "# 学术写作原则 v3\n")):
        relevant = {"全文", "引文与综述"}
        functions = set(chapter.get("functions", []))
        if "problem" in functions:
            relevant.add("问题提出")
        if functions & {"framework", "analysis"}:
            relevant.add("理论与分析")
        sections = re.split(r"(?m)^## (.+)\n", requirements)
        shared["writing_requirements"] = sections[0] + "".join(
            f"## {title}\n{body}" for title, body in zip(sections[1::2], sections[2::2]) if title in relevant
        )
    if "length_plan" in context:
        heading = f"{number}、{chapter['section']}"
        plan_length = context["length_plan"]
        shared["length_plan"] = {k: v for k,v in plan_length.items() if k != "chapters"}
        shared["chapter_length"] = next(row for row in plan_length["chapters"] if row["chapter"] == heading)
    shared.update(
        progressive_structure=True,
        answer_strategy=plan["answer_strategy"],
        framework={key: value for key, value in plan.get("framework", {}).items() if key != "dimensions"},
        chapter_sequence=[{key: row[key] for key in ("id", "section", "task", "bridge") if key in row}
                          for row in context["sections"]],
        source_catalog=selected,
        **({"research_findings": [item for item in context["research_findings"]
                                 if chapter["id"] == "conclusion" or any(
                                     binding["dimension_id"] in dimensions for binding in item["bindings"])]}
           if "research_findings" in context else {"matrix_rows": rows}),
        core_readings={key: note for key, note in plan["core_readings"].items() if key in source_ids},
    )
    if "literature" in chapter.get("functions", []):
        shared.update(review_paths=plan["review_paths"], review_synthesis=plan["review_synthesis"])
    if requirements.startswith("# 学术写作原则 v3\n"):
        shared.pop("design", None)
        shared.pop("language_texts", None)
        shared["answer_strategy"] = _clean_author_prose(shared["answer_strategy"])
        shared["chapter_sequence"] = [
            {
                "number": idx,
                "section": row["section"],
                **({"task": _clean_author_prose(row["task"])} if row.get("task") else {}),
                **({"bridge": _clean_author_prose(row["bridge"])} if row.get("bridge") else {}),
            }
            for idx, row in enumerate(context["sections"], 1)
        ]
        shared["framework"] = {
            key: _clean_author_prose(value)
            for key, value in shared.get("framework", {}).items()
            if key in ("core_concept", "prior_explanation", "gap", "theory_choice", "deduction", "increment")
            and value
        }
        shared["source_catalog"] = {
            sid: _compact_source_entry(sid, entry) for sid, entry in selected.items()
        }
        shared["core_readings"] = {
            key: _compact_core_reading(note) for key, note in shared["core_readings"].items()
        }
        if "research_findings" in shared:
            cleaned_findings = _clean_research_findings(shared["research_findings"], context.get("matrix", {}).get("rows"))
            if cleaned_findings:
                shared["research_findings"] = cleaned_findings
            else:
                shared.pop("research_findings", None)
        if "literature" in chapter.get("functions", []):
            shared["review_paths"] = _author_review_paths(plan.get("review_paths", []))
            shared["review_synthesis"] = _clean_author_prose(plan.get("review_synthesis", ""))
            shared.pop("research_findings", None)
        chapter = _author_chapter_outline(chapter, number)
    return {"context_version": "chapter_v1", "task": shared,
            "chapter_only": {key: value for key, value in chapter.items() if key != "sections"},
            "chapter_number": number, "prior_chapters": [
                {"chapter": item["chapter"], "references": [
                    {"source_id": ref["source_id"], "marker": ref["marker"], "entry": ref["entry"]}
                    for ref in item["draft"]["references"]
                ]}
                for item in prior
            ]}


def draft_chapters(provider, context, folder, used):
    """Keep chapter requests separate and pass earlier reasoning and references forward."""
    chapters = []
    first = folder / "chapter_001"
    saved_request = next((path for path in (first / "chapter_request.json", first / "request.json")
                          if path.is_file()), None)
    legacy = saved_request is not None and not load(saved_request).get("context_version")
    for number, chapter in enumerate(context["sections"], 1):
        path = folder / f"chapter_{number:03d}"
        request = chapter_request(context, chapter, number, chapters, legacy=legacy)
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


def normalize_saved_chapter(heading, response):
    """Reconcile transport formatting without modifying provider records."""
    manuscript = response["manuscript"].strip()
    lines = manuscript.splitlines()
    if lines and lines[0] == f"# {heading}":
        lines = ["#" + line if re.match(r"^#{1,5} ", line) else line for line in lines]
        manuscript = "\n".join(lines)
    if re.findall(r"^#{1,2} (.+)$", manuscript, re.MULTILINE) == [heading]:
        claims = [
            dict(claim, section=heading) if claim["text"] and claim["text"] in manuscript else claim
            for claim in response["claims"]
        ]
        return dict(response, manuscript=manuscript, claims=claims)
    return response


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
    chapters = [normalize_saved_chapter(heading, chapter) for heading, chapter in zip(expected, chapters)]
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
            norm = _strip_outer_parens(marker)
            if (key in references and _strip_outer_parens(references[key]["marker"]) != norm
                    or norm in markers and markers[norm] != key):
                raise ValueError("Incompatible citations across saved chapters")
            references.setdefault(key, item)
            markers[norm] = key
        for claim in response["claims"]:
            if claim["section"] != heading:
                raise ValueError(f"Claim outside its saved chapter: {heading}")
            claims.append(dict(claim, claim_id=f"C{len(claims) + 1:04d}"))
    parts.append("## 参考文献\n" + "\n".join(item["entry"] for item in references.values()))
    return dict(abstract, manuscript="\n\n".join(parts) + "\n",
                references=list(references.values()), claims=claims)


def revision_delta(previous, draft, requirements, *, merged_references=False):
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
        if merged_references:
            allowed.add("参考文献")
        if not allowed or set(changed) - allowed:
            raise ValueError("Revision changed prose outside the sections identified by independent review")
    return {"sections": changed, "before_sha256": value_hash(previous), "after_sha256": value_hash(draft),
            "requirements": requirements}


def manuscript_parts(text):
    parts = re.split(r"^## (.+)\n", text, flags=re.MULTILINE)
    headings = parts[1::2]
    if len(headings) != len(set(headings)):
        raise ValueError("Manuscript has duplicate headings")
    return parts[0], dict(zip(headings, parts[2::2]))


def scoped_revision_request(context, previous, feedback):
    issues = feedback.get("independent_review") if feedback else None
    if not issues:
        return None
    _, sections = manuscript_parts(previous["manuscript"])
    headings = [heading for heading in sections if heading not in {"摘要", "参考文献"}]
    targets = {}
    for issue in issues:
        matched = [heading for heading in headings if issue["location"].startswith(heading)]
        if len(matched) != 1:
            return None
        targets.setdefault(matched[0], []).append(issue)
    subset = []
    for number, chapter in enumerate(context["sections"], 1):
        heading = f"{number}、{chapter['section']}"
        if heading in targets:
            subsection = chapter_request(context, chapter, number, [])
            subset.append({"heading": heading, "body": sections[heading],
                           "issues": targets[heading], "writing_context": subsection})
    if len(subset) != len(targets):
        return None
    revision_task = {key: context[key] for key in
                     ("pack_id", "research_question", "language_texts", "writing_requirements", "progressive_structure")
                     if key in context}
    if context.get("writing_requirements", "").startswith("# 学术写作原则 v3\n"):
        revision_task.pop("language_texts", None)
        plan = context.get("reviewed_writing_plan", {})
        if plan.get("answer_strategy"):
            revision_task["answer_strategy"] = _clean_author_prose(plan["answer_strategy"])
        revision_task["chapter_sequence"] = [
            {
                "number": idx,
                "section": row["section"],
                **({"task": _clean_author_prose(row["task"])} if row.get("task") else {}),
                **({"bridge": _clean_author_prose(row["bridge"])} if row.get("bridge") else {}),
            }
            for idx, row in enumerate(context["sections"], 1)
        ]
    return {"task": revision_task,
            "section_revision": subset, "references": previous["references"],
            "base_draft_sha256": value_hash(previous)}


def full_rewrite_request(context, previous, feedback):
    """Build a streamlined full-draft / full-rewrite request for v3 progressive tasks."""
    requirements = context.get("writing_requirements", "")
    plan = context.get("reviewed_writing_plan", {})
    if (not requirements.startswith("# 学术写作原则 v3\n")
            or not context.get("progressive_structure")
            or "answer_strategy" not in plan):
        return {"task": context, "previous_draft": previous, "revision_requirements": feedback}
    shared = {
        key: context[key]
        for key in ("pack_id", "research_question", "writing_requirements", "writing_budget", "length_plan")
        if key in context
    }
    shared["progressive_structure"] = True
    shared["answer_strategy"] = _clean_author_prose(plan["answer_strategy"])
    shared["chapter_sequence"] = [
        {
            "number": idx,
            "section": row["section"],
            **({"task": _clean_author_prose(row["task"])} if row.get("task") else {}),
            **({"bridge": _clean_author_prose(row["bridge"])} if row.get("bridge") else {}),
        }
        for idx, row in enumerate(context["sections"], 1)
    ]
    shared["sections"] = [
        _author_chapter_outline(chapter, idx)
        for idx, chapter in enumerate(context["sections"], 1)
    ]
    shared["framework"] = {
        key: _clean_author_prose(value)
        for key, value in plan.get("framework", {}).items()
        if key in ("core_concept", "prior_explanation", "gap", "theory_choice", "deduction", "increment")
        and value
    }
    if plan.get("review_paths"):
        shared["review_paths"] = _author_review_paths(plan["review_paths"])
    if plan.get("review_synthesis"):
        shared["review_synthesis"] = _clean_author_prose(plan["review_synthesis"])
    if "research_findings" in context:
        cleaned_findings = _clean_research_findings(context["research_findings"], context.get("matrix", {}).get("rows"))
        if cleaned_findings:
            shared["research_findings"] = cleaned_findings
    source_ids = {
        sid
        for chapter in context["sections"]
        for section in chapter.get("subsections", [])
        for sid in section.get("source_ids", [])
    }
    for row in context.get("matrix", {}).get("rows", []):
        source_ids.update(item["material_id"] for item in row.get("evidence", []))
        source_ids.update(row.get("theory_source_ids", []))
    selected = {key: val for key, val in context["source_catalog"].items() if key in source_ids}
    shared["source_catalog"] = {
        sid: _compact_source_entry(sid, entry) for sid, entry in selected.items()
    }
    shared["core_readings"] = {
        key: _compact_core_reading(note)
        for key, note in plan.get("core_readings", {}).items()
        if key in source_ids
    }
    return {
        "context_version": "full_v1",
        "task": shared,
        "previous_draft": previous,
        "revision_requirements": feedback,
    }


def merge_scoped_revision(previous, revised, request):
    if (request["base_draft_sha256"] != value_hash(previous)
            or revised["pack_id"] != previous["pack_id"]):
        raise ValueError("Section revision belongs to a different draft")
    opening, sections = manuscript_parts(previous["manuscript"])
    prefix, replacement = manuscript_parts(revised["manuscript"])
    targets = {item["heading"] for item in request["section_revision"]}
    if prefix.strip() or set(replacement) != targets or any(
            item["section"] not in targets for item in revised["claims"]):
        raise ValueError("Section revision exceeds the approved scope")
    sections.update({key: value.rstrip() + "\n\n" for key, value in replacement.items()})
    claims = [item for item in previous["claims"] if item["section"] not in targets] + revised["claims"]
    references = {item["source_id"]: item for item in previous["references"]}
    markers = {_strip_outer_parens(item["marker"]): item["source_id"] for item in previous["references"]}
    for item in revised["references"]:
        key, marker = item["source_id"], item["marker"]
        norm = _strip_outer_parens(marker)
        if (key in references and _strip_outer_parens(references[key]["marker"]) != norm
                or markers.get(norm, key) != key):
            raise ValueError("Section revision changed a shared citation definition")
        references.setdefault(key, item)
        markers[norm] = key
    cited = {key for item in claims for key in item["source_ids"]}
    body = opening + "".join(f"## {heading}\n{value}" for heading, value in sections.items()
                              if heading != "参考文献")
    refs = [item for key, item in references.items()
            if key in cited or citation_marker_matches(item["marker"], body)]
    text = body.rstrip() + "\n\n## 参考文献\n" + "\n".join(item["entry"] for item in refs) + "\n"
    return dict(previous, manuscript=text, references=refs,
                claims=[dict(item, claim_id=f"C{index:04d}") for index, item in enumerate(claims, 1)])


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
            request = full_rewrite_request(context, previous, feedback)
            chapter_drafts = []
            scoped = (scoped_revision_request(context, previous, feedback)
                      if previous and task.get("progressive_structure") else None)
            if scoped is not None:
                request = scoped
                write(folder / "section_revision_request.json", scoped)
            if not previous and task.get("reviewed_writing_plan", {}).get("plan_contract") == "progressive_v2":
                chapter_drafts = draft_chapters(provider, context, folder, used)
                request = abstract_chapters_request(context, chapter_drafts)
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
            if scoped is not None:
                draft = merge_scoped_revision(previous, draft, scoped)
                write(folder / "merged_revision.json", draft)
            if previous is not None and task.get("reviewed_writing_plan", {}).get("plan_contract") == "progressive_v2":
                write(folder / "revision_delta.json", revision_delta(previous, draft, feedback,
                                                                            merged_references=scoped is not None))
            intake = receive(task, draft)
            if previous is not None:
                before = load(work / f"attempt_{number - 1:03d}/intake.json")
                write(folder / "revision_length.json", {
                    "sections": revision_lengths(before["section_characters"], intake["section_characters"]),
                    "before_total": sum(before["section_characters"].values()),
                    "after_total": sum(intake["section_characters"].values()),
                })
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
                request = {
                    'task': context, 'draft': draft, 'content_sha256': intake['content_sha256'],
                    'review_focus': (
                        '核对引言的社会学疑问、综述的认识推进、理论推导、章节分工、经验过程与结论回应。'
                        '定位重复防御句，说明如何保留有证据功能的限定。'
                        '每条问题注明位置、缺失推理及可用证据或可辩护的较窄主张，优先提出局部改法。'
                    ),
                }
                if "length_report" in intake:
                    request["length_report"] = intake["length_report"]
                if scoped is not None:
                    request["revision_focus"] = [
                        {"heading": item["heading"], "issues": item["issues"]}
                        for item in scoped["section_revision"]
                    ]
                saved_request = folder / "reviewer" / "request.json"
                if saved_request.is_file():
                    legacy = {key: value for key, value in request.items() if key != "review_focus"}
                    if load(saved_request) == legacy:
                        request = legacy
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
        original_request = load(first / expected_dirs[0] / "chapter_request.json")
        legacy = not original_request.get("context_version")
        context = original_request["task"] if legacy else author_context(task)
        for index, (name, ident) in enumerate(zip(expected_dirs, first_row["chapter_invocations"]), 1):
            chapter_dir = first / name
            chapter = context["sections"][index - 1]
            expected_request = chapter_request(context, chapter, index, saved_chapters, legacy=legacy)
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
    merged = folder / "merged_revision.json"
    draft = load(merged if merged.is_file() else folder / (
        'assembled_draft.json' if progressive and folder == first else 'author/response.json'))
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
            if (attempt / "section_revision_request.json").is_file():
                scoped = load(attempt / "section_revision_request.json")
                if scoped != scoped_revision_request(author_context(task), previous_draft, previous_feedback):
                    raise ValueError("Section revision no longer matches the independently reviewed scope")
                current_draft = merge_scoped_revision(previous_draft, current_draft, scoped)
                if current_draft != load(attempt / "merged_revision.json"):
                    raise ValueError("Stored section revision differs from its reconstruction")
            if previous_draft is not None and load(attempt / "revision_delta.json") != revision_delta(
                    previous_draft, current_draft, previous_feedback,
                    merged_references=(attempt / "merged_revision.json").is_file()):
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
    measurements = load(final / 'intake.json').get('length_report')
    return {**({'length_report': measurements} if measurements else {}),
            'status': 'passed', 'destination': ('formal_candidate_single_delivery'
                                                  if report['scope'] == 'formal_candidate'
                                                  else 'experimental_single_delivery'), 'scope': report['scope'],
            'formal_eligible': False, 'submission_enabled': False,
            'files': {name: str(final / name) for name in ('manuscript.md', 'intake.json', 'quality_review.json')}}
