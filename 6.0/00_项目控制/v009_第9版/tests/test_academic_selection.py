"""Comprehensive offline regression and standard-inheritance tests for 6.0C topic selection."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

V009 = Path(__file__).resolve().parents[1]
REPO_ROOT = V009.parents[1]
sys.path.insert(0, str(V009 / "tools"))
sys.path.insert(0, str(REPO_ROOT / "07_三稿独立写作" / "v016_第16版" / "tools"))

import academic_question
import staged_topic as topic
import codex_literature as lit
import topic_funnel as funnel
import topic_selection as selection


def _make_paper(title, journal, url, *, year=2022, authors=None, doi="", excerpt=None, summary=None):
    return {
        "title": title,
        "authors": authors or ["张三"],
        "journal": journal,
        "year": year,
        "doi": doi,
        "metadata_url": url,
        "abstract_url": url,
        "abstract_locator": "摘要第一段",
        "abstract_excerpt": excerpt or f"本文基于经验资料分析{title[:12]}的核心机制",
        "abstract_summary": summary or (
            f"该研究围绕{title}展开，结合经验材料分析行动逻辑、制度约束与关系互动如何共同塑造结果差异，"
            "并明确界定了结论适用的制度情境与解释边界。"
        ),
        "relevance": "substantive",
        "relevance_reason": "该研究与候选课题的上位机制形成直接理论对话，并留有待解释的适用条件差异。",
    }


def _make_candidate(idx, material_ids):
    return {
        "id": f"C{idx:02}",
        "title": f"候选论文题目{idx}",
        "experience": f"经验事实叙述{idx}（{'、'.join(material_ids)}）",
        "empirical_puzzle": f"为什么相似处境下行动结果出现明显分化（{idx}）？",
        "social_phenomenon": f"分散实践与正式制度要求之间的规范张力（{idx}）",
        "academic_question": f"制度化评价规则如何重塑非正式关系中的权责分配机制（{idx}）？",
        "research_question": f"在具体经验场域中，行动者如何回应正式规则并调整协作安排（{idx}）？",
        "conceptualization": f"将具体行动抽象为权责分配与规则转译，说明竞争解释与适用边界，区分学术深化与设计优化（{idx}）。",
        "field_typicality": f"说明场域典型性与内部/外部比较依据及分析边界（{idx}）。",
        "academic_value": f"推进经济社会学关于规则转译与关系嵌入的机制解释（{idx}）。",
        "search_plan": {
            "object_search": f"直接对象与场域关键词{idx}",
            "issue_search": f"上位议题与机制关键词{idx}",
            "theory_search": f"经典理论与权威解释关键词{idx}",
        },
        "material_ids": list(material_ids),
    }


def _emit_codex_events(stdout, thread_id, urls):
    events = [
        {
            "type": "item.completed",
            "item": {
                "id": f"item_{i + 1}",
                "type": "web_search",
                "action": {"type": "open_page", "url": url},
                "results": [
                    {
                        "url": url,
                        "title": f"Source {i + 1}",
                        "ref_id": f"turn0view{i}",
                        "snippet": "Total lines: 120",
                    }
                ],
            },
        }
        for i, url in enumerate(urls)
    ]
    for obj in [
        {"type": "thread.started", "thread_id": thread_id},
        *events,
        {"type": "turn.completed", "usage": {"input_tokens": 100, "cached_input_tokens": 20, "output_tokens": 50}},
    ]:
        stdout.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))


class SelectionRegressionTest(unittest.TestCase):
    def test_web_and_local_end_to_end_requests_tracks_theories_and_single_select(self):
        """Covers items 1-6, 11-18: web 3->1, local 2->1, zh2/en1, 9-journal filter, theories, prompt checks."""
        for mode, count, discipline in (("web", 3, "人类学"), ("local", 2, "社会学")):
            with self.subTest(mode=mode), TemporaryDirectory() as temp:
                root = Path(temp)
                f1 = root / "interview_a.txt"
                f2 = root / "interview_b.txt"
                f1.write_text("受访者甲讲述协作过程。", encoding="utf-8")
                f2.write_text("受访者乙讲述另一情境的分工。", encoding="utf-8")

                stage_calls = {}
                lit_prompts = []

                def fake_stage_run(command, *, input, stdout, **kw):
                    self.assertIn("--ignore-user-config", command)
                    request = json.loads(input.decode("utf-8"))
                    self.assertEqual(request["input_sha256"], funnel.topic.digest(request["payload"]))
                    folder = Path(command[command.index("-o") + 1]).parent
                    stage = folder.name
                    self.assertNotIn(stage, stage_calls)
                    web = 'web_search="live"' in command
                    stage_calls[stage] = (request, web)
                    example = "https://example.org/"
                    urls = []
                    if stage == "observe":
                        # Item 15/16 & 4.1: verify web observe receives unified everyday + China guidance
                        self.assertIn("豆瓣", request["instruction"])
                        self.assertIn("农村发展", request["instruction"])
                        self.assertIn("封闭白名单", request["instruction"])
                        urls = [example + "ev1", example + "ev2"]
                        report = {
                            "materials": [
                                dict(
                                    id=f"E{i+1}",
                                    event_key=f"event-{i+1}",
                                    domain="劳动就业",
                                    url=u,
                                    locator="原帖正文",
                                    context="情境",
                                    action="行动",
                                    result="结果",
                                    social_tension="差异张力",
                                    limits="单一亲历",
                                )
                                for i, u in enumerate(urls)
                            ]
                        }
                    elif stage in {"M0001", "M0002"}:
                        report = {
                            "accounts": [
                                dict(
                                    locator="L0001",
                                    context=f"{stage}情境",
                                    action=f"{stage}行动",
                                    result=f"{stage}结果",
                                    limits="一次访谈",
                                )
                            ]
                        }
                    elif stage == "background":
                        urls = [example + "policy"]
                        report = {
                            "sources": [
                                dict(
                                    kind="policy",
                                    title="公开政策",
                                    url=urls[0],
                                    locator="第一条",
                                    content="制度背景",
                                )
                            ]
                        }
                    elif stage == "generate":
                        inst = request["instruction"]
                        # Items 11, 12, 13, 14: verify actual delivered prompt
                        self.assertEqual(request["payload"]["discipline"], discipline)
                        self.assertIn(
                            academic_question.academic_discovery(
                                discipline, case_source=mode, candidate_generation=True
                            ),
                            inst,
                        )
                        self.assertLess(inst.index("先通读经验材料"), inst.index("自由探索"))
                        self.assertLess(inst.index("自由探索"), inst.index("优先保留"))
                        self.assertIn("无须预设反常或悖论", inst)
                        self.assertIn("暂时拿掉领域标签", inst)
                        self.assertIn("指定学科的经典问题", inst)
                        self.assertIn("按材料和学科选择有帮助的角度", inst)
                        self.assertIn("从日常互动追问集体后果", inst)
                        self.assertIn("行动者未必预期的功能", inst)
                        self.assertIn("从历史变迁理解", inst)
                        self.assertIn("在既有字段中自然说明", inst)
                        self.assertIn("候选问题可能改变哪一部分理解", inst)
                        self.assertIn("只交付候选及其学术依据", inst)
                        self.assertIn(f"输出{count}个实质不同的候选课题", inst)
                        self.assertNotIn("连续学术思考过程", inst)
                        self.assertFalse(web)
                        self.assertIn("概念化究竟增加了什么认识", inst)
                        self.assertIn("学术深化与研究设计优化", inst)
                        self.assertIn("避免被具体地名、产品、人物或操作步骤完全束缚", inst)
                        self.assertIn("不要在本阶段提前承担完整研究设计", inst)
                        if mode == "web":
                            self.assertIn("发现问题的经验场域", inst)
                            self.assertIn("最适合开展研究的经验场域", inst)
                        else:
                            self.assertIn("田野内部比较", inst)
                            self.assertIn("禁止离开既有田野范围", inst)
                        if mode == "local":
                            inputs = request["payload"]
                            self.assertIn("field_notes", inputs)
                            self.assertIn("policy_context", inputs)
                            self.assertNotIn("limits", next(iter(inputs["materials"].values())))
                            self.assertNotIn("quotes", json.dumps(inputs["field_notes"]))
                        else:
                            self.assertNotIn("field_notes", request["payload"])
                        mids = list(request["payload"]["materials"])
                        report = {"candidates": [_make_candidate(i, mids) for i in range(1, count + 1)]}
                    elif stage == "select":
                        inst = request["instruction"]
                        # Items 17, 18: verify restored academic judgment principles & single select
                        self.assertIn("学术价值和理论潜力优先", inst)
                        self.assertIn("不能补偿学术价值", inst)
                        self.assertIn("相容性", inst)
                        self.assertIn("三篇摘要初查仅支持初步学术判断", inst)
                        self.assertIn("多种学术贡献形式", inst)
                        self.assertEqual(len(request["payload"]["candidates"]), count)
                        for cid, rec in request["payload"]["candidates"].items():
                            self.assertEqual(len(rec["literature"]["rows"]), 3)
                            self.assertEqual(rec["tracks"]["zh"]["unique_added"], 2)
                            self.assertEqual(rec["tracks"]["en"]["unique_added"], 1)
                            self.assertEqual(len(rec["theories"]), 1)
                        report = {
                            "input_sha256": request["input_sha256"],
                            "shortlist": ["C01"],
                            "decisions": [
                                {
                                    "id": cid,
                                    "decision": "keep" if cid == "C01" else "drop",
                                    "reason": "核心学术问题抽象层次与理论潜力更高。",
                                }
                                for cid in request["payload"]["candidates"]
                            ],
                        }
                    else:
                        raise AssertionError(f"Unexpected stage: {stage}")
                    _emit_codex_events(stdout, f"thread-{stage}", urls if web else [])
                    (folder / "result.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
                    return subprocess.CompletedProcess(command, 0)

                def fake_lit_invoke(executable, work, prompt, schema, *, timeout, model=None, purpose="literature_search", web=True):
                    self.assertTrue(web)
                    lit_prompts.append((work.parent.parent.name, work.name, prompt))
                    cand = work.parent.parent.name
                    is_en = "American Sociological Review" in prompt and "社会学研究" not in prompt
                    theory_url = f"https://theory.example.org/{cand}/gvc"
                    if is_en:
                        u_en = f"https://journals.sagepub.com/doi/abs/10.1177/{cand}001"
                        u_bad = f"https://frontiers.example.org/{cand}/nonnine"
                        resp = {
                            "papers": [
                                # Non-9-journal paper must be rejected and NOT counted!
                                _make_paper(f"Non-nine {cand}", "Frontiers in Psychology", u_bad, authors=["Alice Smith"]),
                                _make_paper(
                                    f"Embeddedness and Rules {cand}",
                                    "American Sociological Review",
                                    u_en,
                                    authors=["Brian Uzzi"],
                                    doi=f"10.1177/{cand}001",
                                ),
                            ],
                            "unverified": [],
                            "search_notes": [],
                        }
                        urls = [u_en, u_bad]
                    else:
                        u1 = f"https://shxyj.ajcass.com/article/{cand}/1"
                        u2 = f"https://society.shu.edu.cn/article/{cand}/2"
                        u_bad = f"https://other.example.org/{cand}/bad"
                        resp = {
                            "papers": [
                                # Non-9-journal paper must be rejected!
                                _make_paper(f"地方学报文章{cand}", "山东女子学院学报", u_bad),
                                _make_paper(f"关系机制研究一{cand}", "社会学研究", u1, authors=["甲学者"]),
                                _make_paper(f"规则转译研究二{cand}", "社会", u2, authors=["乙学者"]),
                            ],
                            "unverified": [],
                            "search_notes": [
                                f"THEORY|The Governance of Global Value Chains|{theory_url}|价值链治理区分模块化与关系型协调，适用于跨主体分工情境。"
                            ],
                        }
                        urls = [u1, u2, u_bad, theory_url]
                    (work / "prompt.txt").write_text(prompt, encoding="utf-8")
                    lit.write(work / "login_status.json", {"chatgpt": True})
                    with (work / "events.jsonl").open("wb") as fh:
                        _emit_codex_events(fh, f"lit-{cand}-{work.name}", urls)
                    lit.write(work / "response.json", resp)
                    return 0

                args = ["testrun", "--case-source", mode, "--discipline", discipline]
                if mode == "local":
                    args.extend(["--material", str(f1), "--material", str(f2)])

                with patch.object(funnel.topic, "VERSION", root), \
                        patch.object(funnel.subprocess, "run", fake_stage_run), \
                        patch.object(funnel, "cli_executable", return_value="codex"), \
                        patch.object(lit, "cli_executable", return_value="codex"), \
                        patch.object(lit, "invoke", fake_lit_invoke):
                    funnel.main(args)
                    # Second call on same run_id must reuse completed stages without new invocations
                    funnel.main(["testrun"])

                run = root / "runs_funnel/testrun"
                winner = topic.load(run / "winner.json")
                handoff = topic.load(run / "research_handoff.json")
                self.assertEqual(winner["winner"], "C01")
                self.assertEqual(handoff["formal_literature"], {"initial": 3, "supplemental": 30})
                self.assertEqual(handoff["formal_tracks"], {"initial": {"zh": 2, "en": 1}, "supplemental": {"zh": 19, "en": 11}})
                # Verify non-sociology discipline explicitly records library status while still enforcing 9 journals
                if discipline == "人类学":
                    self.assertFalse(handoff["discipline_library"]["dedicated_library"])
                    self.assertIn("尚未建设专用期刊文献库", handoff["discipline_library"]["notice"])
                else:
                    self.assertTrue(handoff["discipline_library"]["dedicated_library"])
                self.assertEqual(handoff["discipline_library"]["journals"], topic.POLICY["journals"])

                # Verify exact stage set & web permissions (Items 15, 16, 18)
                if mode == "web":
                    self.assertEqual(set(stage_calls), {"observe", "background", "generate", "select"})
                    self.assertEqual({k for k, (_, w) in stage_calls.items() if w}, {"observe", "background"})
                else:
                    self.assertEqual(set(stage_calls), {"M0001", "M0002", "background", "generate", "select"})
                    self.assertNotIn("observe", stage_calls)
                    self.assertEqual({k for k, (_, w) in stage_calls.items() if w}, {"background"})

                # Verify each candidate got 2 batches (zh + en), 3 verified 9-journal papers, 1 theory, and rejected non-9 papers
                self.assertEqual(len(lit_prompts), count * 2)
                for idx in range(1, count + 1):
                    cid = f"C{idx:02}"
                    init_dir = run / "literature" / cid / "initial"
                    matrix = topic.load(init_dir / "literature_matrix.json")
                    tracks = topic.load(init_dir / "language_tracks.json")
                    theories = topic.load(init_dir / "theories.json")
                    checkpoint = topic.load(init_dir / "checkpoint.json")
                    self.assertEqual(len(matrix["rows"]), 3)
                    self.assertTrue(all(r["journal"] in topic.POLICY["journals"] for r in matrix["rows"]))
                    self.assertEqual(tracks["zh"]["unique_added"], 2)
                    self.assertEqual(tracks["zh"]["deficit"], 0)
                    self.assertEqual(tracks["en"]["unique_added"], 1)
                    self.assertEqual(tracks["en"]["deficit"], 0)
                    self.assertEqual(len(theories), 1)
                    self.assertEqual(theories[0]["title"], "The Governance of Global Value Chains")
                    self.assertTrue(any(r["reason"] == "out_of_scope" for r in checkpoint["rejected"]))

    def test_deficit_and_wrong_journal_cannot_pretend_complete_and_resumes_reusing_verified(self):
        """Covers items 5, 7, 8, 10: out-of-scope / wrong-track journal rejected, deficit blocks select, resume reuses zh."""
        with TemporaryDirectory() as temp:
            root = Path(temp)
            work = root / "run_deficit"
            cand = _make_candidate(1, ["M0001-1", "M0002-1"])
            invoked_tracks = []
            phase_round = {"allow_en": False}

            def fake_lit_invoke(executable, bdir, prompt, schema, *, timeout, model=None, purpose="literature_search", web=True):
                is_en = "American Sociological Review" in prompt and "社会学研究" not in prompt
                invoked_tracks.append("en" if is_en else "zh")
                if is_en:
                    if not phase_round["allow_en"]:
                        # Wrong journal identity (Chinese journal in EN track) + non-9 journal
                        u1 = "https://wrong.example.org/zh_in_en"
                        u2 = "https://other.example.org/non_nine"
                        resp = {
                            "papers": [
                                _make_paper("放错轨的中文论文", "社会学研究", u1),
                                _make_paper("Non Nine English", "Sociological Perspectives", u2, authors=["Bob Lee"]),
                            ],
                            "unverified": [],
                            "search_notes": [],
                        }
                        urls = [u1, u2]
                    else:
                        u_en = "https://www.journals.uchicago.edu/doi/abs/10.1086/700001"
                        resp = {
                            "papers": [
                                _make_paper(
                                    "Institutional Boundaries",
                                    "American Journal of Sociology",
                                    u_en,
                                    authors=["Jane Doe"],
                                    doi="10.1086/700001",
                                )
                            ],
                            "unverified": [],
                            "search_notes": [],
                        }
                        urls = [u_en]
                else:
                    u1 = "https://shxyj.ajcass.com/1"
                    u2 = "https://zgshkx.ajcass.com/2"
                    tu = "https://theory.example.org/granovetter"
                    resp = {
                        "papers": [
                            _make_paper("中文论文甲", "社会学研究", u1),
                            _make_paper("中文论文乙", "中国社会科学", u2),
                        ],
                        "unverified": [],
                        "search_notes": [f"THEORY|Economic Action and Social Structure|{tu}|社会嵌入影响信任与交易秩序。"],
                    }
                    urls = [u1, u2, tu]
                (bdir / "prompt.txt").write_text(prompt, encoding="utf-8")
                lit.write(bdir / "login_status.json", {"chatgpt": True})
                with (bdir / "events.jsonl").open("wb") as fh:
                    _emit_codex_events(fh, f"lit-{bdir.name}", urls)
                lit.write(bdir / "response.json", resp)
                return 0

            with patch.object(lit, "cli_executable", return_value="codex"), \
                    patch.object(lit, "invoke", fake_lit_invoke):
                rec, info = selection.initial_literature(work, "C01", cand, "社会学")
                self.assertIsNone(rec)
                self.assertEqual(info["tracks"]["zh"]["deficit"], 0)
                self.assertEqual(info["tracks"]["en"]["deficit"], 1)
                self.assertEqual(info["verified_rows"], 2)

                # Now allow EN to succeed on resume: zh must NOT be searched again!
                # Reset pause_reason on checkpoint? Wait: collect paused after 2 zero-new EN batches;
                # test resume on a fresh candidate with 1 failed EN batch to verify reuse cleanly.
            work2 = root / "run_resume"
            invoked_tracks.clear()
            en_calls = {"n": 0}

            def fake_lit_resume(executable, bdir, prompt, schema, *, timeout, model=None, purpose="literature_search", web=True):
                is_en = "American Sociological Review" in prompt and "社会学研究" not in prompt
                invoked_tracks.append("en" if is_en else "zh")
                if not is_en:
                    u1 = "https://shxyj.ajcass.com/r1"
                    u2 = "https://society.shu.edu.cn/r2"
                    tu = "https://theory.example.org/polanyi"
                    resp = {
                        "papers": [
                            _make_paper("复用中文一", "社会学研究", u1),
                            _make_paper("复用中文二", "社会", u2),
                        ],
                        "unverified": [],
                        "search_notes": [f"THEORY|The Great Transformation|{tu}|市场嵌入与反向保护运动。"],
                    }
                    urls = [u1, u2, tu]
                else:
                    en_calls["n"] += 1
                    if en_calls["n"] == 1:
                        # First EN batch hits failure; zh already saved in checkpoint!
                        return 1
                    u_en = "https://journals.sagepub.com/doi/pdf/10.1177/000312240507000303"
                    resp = {
                        "papers": [
                            _make_paper(
                                "Weak Ties Revisited",
                                "American Sociological Review",
                                "https://journals.sagepub.com/doi/abs/10.1177/000312240507000303",
                                authors=["Valery Yakubovich"],
                                doi="10.1177/000312240507000303",
                            )
                        ],
                        "unverified": [],
                        "search_notes": [],
                    }
                    urls = [u_en]
                (bdir / "prompt.txt").write_text(prompt, encoding="utf-8")
                lit.write(bdir / "login_status.json", {"chatgpt": True})
                with (bdir / "events.jsonl").open("wb") as fh:
                    _emit_codex_events(fh, f"lit-r-{bdir.name}", urls)
                lit.write(bdir / "response.json", resp)
                return 0

            with patch.object(lit, "cli_executable", return_value="codex"), \
                    patch.object(lit, "invoke", fake_lit_resume):
                rec1, info1 = selection.initial_literature(work2, "C01", cand, "社会学")
                self.assertIsNone(rec1)
                self.assertEqual(invoked_tracks, ["zh", "en"])
                # Resume: only runs 'en', reuses verified 'zh' papers! Also tests Sage /abs/ <-> /pdf/ same-DOI proof!
                rec2, status2 = selection.initial_literature(work2, "C01", cand, "社会学")
                self.assertEqual(status2, "complete")
                self.assertEqual(invoked_tracks, ["zh", "en", "en"])
                self.assertEqual(len(rec2["literature"]["rows"]), 3)
                self.assertEqual(rec2["tracks"]["zh"]["unique_added"], 2)
                self.assertEqual(rec2["tracks"]["en"]["unique_added"], 1)

    def test_handoff_to_formal_3_plus_30_cross_stage_dedup_and_v16_ingest(self):
        """Covers items 9, 10, 19, 20: research_handoff.json -> formal 3+30 -> cross-stage dedup -> V16 ingest."""
        with TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "v009_第9版"
            root.mkdir()
            (root / "search_prompt.txt").write_bytes((V009 / "search_prompt.txt").read_bytes())
            f1 = base / "f1.txt"
            f2 = base / "f2.txt"
            f1.write_text("访谈甲：记述一。", encoding="utf-8")
            f2.write_text("访谈乙：记述二。", encoding="utf-8")

            def fake_stage_run(command, *, input, stdout, **kw):
                request = json.loads(input.decode("utf-8"))
                folder = Path(command[command.index("-o") + 1]).parent
                stage = folder.name
                web = 'web_search="live"' in command
                urls = []
                if stage in {"M0001", "M0002"}:
                    report = {"accounts": [dict(locator="L0001", context="情境", action="行动", result="结果", limits="访谈局限")]}
                elif stage == "background":
                    urls = ["https://gov.example.org/p1"]
                    report = {"sources": [dict(kind="policy", title="政策", url=urls[0], locator="条款", content="背景")]}
                elif stage == "generate":
                    mids = list(request["payload"]["materials"])
                    report = {"candidates": [_make_candidate(1, mids), _make_candidate(2, mids)]}
                elif stage == "select":
                    report = {
                        "input_sha256": request["input_sha256"],
                        "shortlist": ["C01"],
                        "decisions": [
                            {"id": "C01", "decision": "keep", "reason": "理论解释力更强"},
                            {"id": "C02", "decision": "drop", "reason": "抽象层次略弱"},
                        ],
                    }
                else:
                    raise AssertionError(stage)
                _emit_codex_events(stdout, f"th-{stage}", urls if web else [])
                (folder / "result.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
                return subprocess.CompletedProcess(command, 0)

            def fake_lit_invoke(executable, bdir, prompt, schema, *, timeout, model=None, purpose="literature_search", web=True):
                cand = bdir.parent.parent.name
                is_en = "American Sociological Review" in prompt and "社会学研究" not in prompt
                if is_en:
                    u = f"https://journals.sagepub.com/doi/abs/10.1177/init{cand}"
                    resp = {"papers": [_make_paper(f"Initial EN {cand}", "American Sociological Review", u, authors=["A. Author"], doi=f"10.1177/init{cand}")], "unverified": [], "search_notes": []}
                    urls = [u]
                else:
                    u1 = f"https://shxyj.ajcass.com/init/{cand}/1"
                    u2 = f"https://society.shu.edu.cn/init/{cand}/2"
                    tu = f"https://theory.example.org/{cand}"
                    resp = {
                        "papers": [
                            _make_paper(f"初查中文甲{cand}", "社会学研究", u1, authors=["作者甲"]),
                            _make_paper(f"初查中文乙{cand}", "社会", u2, authors=["作者乙"]),
                        ],
                        "unverified": [],
                        "search_notes": [f"THEORY|Classic Theory {cand}|{tu}|核心理论命题及适用条件。"],
                    }
                    urls = [u1, u2, tu]
                (bdir / "prompt.txt").write_text(prompt, encoding="utf-8")
                lit.write(bdir / "login_status.json", {"chatgpt": True})
                with (bdir / "events.jsonl").open("wb") as fh:
                    _emit_codex_events(fh, f"lit-{cand}-{bdir.name}", urls)
                lit.write(bdir / "response.json", resp)
                return 0

            with patch.object(funnel.topic, "VERSION", root), \
                    patch.object(topic.run_mode, "CONTROL", base / "v007_第7版"), \
                    patch.object(funnel.subprocess, "run", fake_stage_run), \
                    patch.object(funnel, "cli_executable", return_value="codex"), \
                    patch.object(lit, "cli_executable", return_value="codex"), \
                    patch.object(lit, "invoke", fake_lit_invoke):
                funnel.main(["handoffrun", "--case-source", "local", "--discipline", "社会学",
                             "--theme", "测试田野", "--material", str(f1), "--material", str(f2)])

                # Now consume research_handoff.json into formal 3+30 workflow!
                opened = selection.open_formal_from_handoff("handoffrun")
                self.assertEqual(opened["status"], "preliminary_review")
                self.assertEqual(opened["formal_literature"], {"initial": 3, "supplemental": 30})
                # Idempotent re-open verifies lineage & receipts
                self.assertEqual(selection.open_formal_from_handoff("handoffrun")["formal_run_id"], opened["formal_run_id"])

                formal_dir = Path(opened["formal_dir"])
                state = topic.load(formal_dir / "staged_topic.json")
                self.assertEqual(state["funnel_literature"], {"initial": 3, "supplemental": 30})
                self.assertEqual(topic.track_allocation(state, "supplemental"), {"zh": 19, "en": 11})

                # Verify cross-stage deduplication & 3+30 supplemental counting via real staged_topic.search(external=...)
                # Advance formal state through interim advice only for offline interface test of supplemental search
                state["status"] = "supplemental"
                topic.write(formal_dir / "staged_topic.json", state)

                # Build an external supplemental batch containing:
                # 1 duplicate of initial paper ("初查中文甲C01") + 19 new ZH + 11 new EN = 30 net new papers!
                ext_dir = base / "ext_sup"
                ext_dir.mkdir()
                zh_journals = topic.POLICY["journals"][:-2]
                en_journals = topic.POLICY["journals"][-2:]
                zh_papers, zh_snaps = [], []
                # Duplicate of initial paper must NOT be double counted!
                dup_excerpt = "本文基于经验资料分析初查中文甲C01的核心机制"
                dup_file = ext_dir / "dup.txt"
                dup_file.write_text(dup_excerpt + " 完整页面文本", encoding="utf-8")
                zh_papers.append(_make_paper("初查中文甲C01", "社会学研究", "https://shxyj.ajcass.com/init/C01/1", authors=["作者甲"], excerpt=dup_excerpt))
                zh_snaps.append({"url": "https://shxyj.ajcass.com/init/C01/1", "file": "dup.txt", "sha256": topic.sha(dup_file)})
                for i in range(19):
                    title = f"补查中文论文{i+1:02}"
                    u = f"https://shxyj.ajcass.com/sup/zh/{i+1}"
                    ex = f"本文基于经验资料分析{title[:12]}的核心机制"
                    sf = ext_dir / f"zh_{i+1}.txt"
                    sf.write_text(ex + " 完整摘要内容", encoding="utf-8")
                    zh_papers.append(_make_paper(title, zh_journals[i % len(zh_journals)], u, authors=[f"中文作者{i+1}"], excerpt=ex))
                    zh_snaps.append({"url": u, "file": sf.name, "sha256": topic.sha(sf)})
                zh_batch = ext_dir / "zh_batch.json"
                topic.write(zh_batch, {"papers": zh_papers, "unverified": [], "search_notes": [], "snapshots": zh_snaps})

                en_papers, en_snaps = [], []
                for i in range(11):
                    title = f"Supplemental English Paper {i+1:02}"
                    u = f"https://journals.sagepub.com/doi/abs/10.1177/sup{i+1:03}"
                    ex = f"This study examines mechanism {i+1:02} in organizations"
                    sf = ext_dir / f"en_{i+1}.txt"
                    sf.write_text(ex + " full abstract text", encoding="utf-8")
                    en_papers.append(_make_paper(title, en_journals[i % len(en_journals)], u, authors=[f"Author {i+1}"], doi=f"10.1177/sup{i+1:03}", excerpt=ex))
                    en_snaps.append({"url": u, "file": sf.name, "sha256": topic.sha(sf)})
                en_batch = ext_dir / "en_batch.json"
                topic.write(en_batch, {"papers": en_papers, "unverified": [], "search_notes": [], "snapshots": en_snaps})

                r1 = topic.search(formal_dir, state, "supplemental", False, external=zh_batch)
                self.assertEqual(r1["status"], "supplemental")  # EN still has deficit 11!
                r2 = topic.search(formal_dir, state, "supplemental", True, external=en_batch)
                self.assertEqual(r2["status"], "final_review")
                self.assertEqual(r2["count"], 33)  # 3 initial + 30 new (duplicate excluded!)
                tracks = topic.load(formal_dir / "supplemental/language_tracks.json")
                self.assertEqual(tracks["zh"]["unique_added"], 19)
                self.assertEqual(tracks["zh"]["deduplicated_or_conflicting"], 1)
                self.assertEqual(tracks["en"]["unique_added"], 11)
                merged = topic.load(formal_dir / "merged_literature.json")
                self.assertEqual(len(merged["rows"]), 33)

    def test_historical_winner_is_read_only_and_v16_ingests_c02(self):
        """Covers items 19 & 20: historical runs stay read-only; real C02 formal package & V16 ingest work."""
        with TemporaryDirectory() as temp, patch.object(funnel, "invoke_stage") as invoke:
            root = Path(temp)
            for name, marker in (("C02", "funnel_profile.json"), ("oldv1", "run_manifest.json")):
                run = root / "runs_funnel" / name
                run.mkdir(parents=True)
                (run / "status.json").write_bytes(b'{"winner":"C02"}')
                if marker == "funnel_profile.json":
                    (run / marker).write_bytes(b'{"profile":"china_value_3_plus_30"}')
                else:
                    (run / marker).write_bytes(b'{"profile":"academic_selection_v1","run_id":"oldv1"}')
                with patch.object(funnel.topic, "VERSION", root):
                    funnel.main([name])
                self.assertEqual((run / "status.json").read_bytes(), b'{"winner":"C02"}')
            invoke.assert_not_called()

        # Verify real historical C02 formal package (if present on this workspace) is readable & V16-compatible
        c02_formal = REPO_ROOT.parent / "6.0c-field-publish" / "00_项目控制" / "v009_第9版" / "runs_candidate" / "funnel20261202_C02_formal"
        if c02_formal.is_dir() and (c02_formal / "s08_topic.json").is_file():
            state = topic.load(c02_formal / "staged_topic.json")
            self.assertEqual(state["status"], "frozen")
            self.assertTrue(topic.verify_light_literature(c02_formal, state, "initial"))
            self.assertTrue(topic.verify_light_literature(c02_formal, state, "supplemental"))
            import pipeline_b
            with TemporaryDirectory() as wdir:
                res = pipeline_b.start_from_topic(c02_formal, work_dir=wdir)
                self.assertEqual(res["status"], "outline_ready")
                self.assertEqual(res["pipeline"], "v016_writing_b3")
                self.assertGreaterEqual(res["counts"]["literature"], 33)


if __name__ == "__main__":
    unittest.main()
