import hashlib
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import research_experiment
import staged_topic
from question_binding import binding, theory_content, theory_review_request
from staged_topic import (ROOT, digest, evidence_hash, init, load, prepare,
                          record_research, write)



class TheoryReviewContextTest(unittest.TestCase):
    def test_request_includes_exact_literature_and_theory_records(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            work = Path(folder)
            (work / "initial").mkdir()
            literature = {"rows": [{"article_id": "A", "abstract": "A limited empirical result"}]}
            theories = [{"theory_id": "T", "locator": "Chapter 2", "claim": "An applicable proposition"}]
            framework = {"core_readings": {"A": {"claims": [{"claim": "Result", "locator": "Abstract"}]}}}
            write(work / "merged_literature.json", literature)
            write(work / "initial/theories.json", theories)
            original = theory_review_request(work, framework)
            self.assertEqual(original["framework"], framework)
            self.assertEqual(original["literature"], literature)
            self.assertEqual(original["theories"], theories)
            theories[0]["locator"] = "Chapter 3"
            write(work / "initial/theories.json", theories)
            self.assertNotEqual(theory_review_request(work, framework)["theories_sha256"],
                                original["theories_sha256"])

    def test_material_request_edit_preserves_theory_but_proposition_edit_does_not(self):
        original = {"dimensions": [{"id": "D", "proposition": "Conditional", "needed_material": "Event A"}]}
        evidence_edit = {"dimensions": [dict(original["dimensions"][0], needed_material="Event B")]}
        theory_edit = {"dimensions": [dict(original["dimensions"][0], proposition="Universal")]}
        self.assertEqual(theory_content(original), theory_content(evidence_edit))
        self.assertNotEqual(theory_content(original), theory_content(theory_edit))

def _sample_research_packet(work: Path):
    events_path = work / "critique_events.jsonl"
    response_path = work / "critique_response.json"
    events_path.write_text(
        "\n".join([
            json.dumps({"type": "thread.started", "thread_id": "crit-thread-001"}),
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 5}}),
        ]),
        encoding="utf-8",
    )
    response_path.write_text(json.dumps({"objections": ["counterexample"]}), encoding="utf-8")
    return {
        "reality": {
            "phenomenon": "Commute shortening and time allocation",
            "search_focus": "Urban commuting and workplace boundary",
            "sources": [{
                "url": "https://example.org/post1",
                "kind": "public_post",
                "supports": "case 1 action sequence",
                "limits": "single retrospective account",
            }],
        },
        "event_packet": {
            "sources": {
                "S1": "https://example.org/post1",
                "S2": "https://example.org/post2",
            },
            "events": [
                {
                    "identity": "E1",
                    "facts": [{
                        "source_id": "S1",
                        "statement": "Moved closer and went home at noon",
                        "use": "midday boundary",
                        "key": True,
                        "status": "single_account",
                    }],
                },
                {
                    "identity": "E2",
                    "facts": [{
                        "source_id": "S2",
                        "statement": "Stayed late at office when living nearby",
                        "use": "evening boundary",
                        "key": True,
                        "status": "single_account",
                    }],
                },
            ],
            "sensitivity": "anonymized ids",
        },
        "exchange": {
            "expectation": "Shorter commute increases discretionary time",
            "observation": "Two workers report opposite outcomes",
            "initial_explanation": "Workplace boundary rules mediate time gains",
            "challenge": "Ordinary time-budget model predicts both",
            "candidate_question": "When do workplace rules absorb commute savings?",
            "research_actor": "research-thread-001",
            "critical_actor": "crit-thread-001",
            "search_focus": "commute time allocation workplace boundary control",
            "critical_receipt": {
                "events": "critique_events.jsonl",
                "response": "critique_response.json",
                "events_sha256": hashlib.sha256(events_path.read_bytes()).hexdigest(),
                "response_sha256": hashlib.sha256(response_path.read_bytes()).hexdigest(),
            },
        },
        "issue_plan": {
            "issue": "Work-life temporal boundaries",
            "why": "Links spatial friction to organizational time claims",
            "object_search": "urban commuting labor supply China",
            "issue_search": "workplace temporal flexibility boundary control",
            "theory_search": "boundary theory time geography",
        },
        "topic_reasoning": {
            "opportunity": {"reasoning": "Competing mechanisms on identical commute savings"},
            "question": {"reasoning": "Distinguishes discretion from time-budget relaxation"},
            "deepening": {"reasoning": "Tests boundary claim versus ordinary scheduling", "change_kind": "academic"},
        },
    }


def _fake_manifest(model_calls=6, search_actions=24):
    workload = {
        "00": {"attempts": 2, "model_calls": model_calls, "timeout_seconds": 120},
        "11": {"native_search_actions": search_actions},
    }
    return {"workload": workload, "workload_sha256": digest(workload)}


def _native_event(url, event_id, snippet):
    return json.dumps({"type": "item.completed", "item": {"type": "web_search", "id": event_id,
                      "results": [{"url": url, "snippet": snippet}]}})


def _native_literature(offset, journal="社会学研究", count=5):
    def invoke(executable, folder, prompt, schema, **kwargs):
        papers, events = [], []
        for number in range(offset, offset + count):
            url = f"https://example.org/paper/{number}"
            excerpt = f"组织派工改变不同制度情境下的劳动分工第{number}条"
            papers.append({"journal": journal, "title": f"派工机制的比较研究第{number}篇",
                           "authors": ["研究者"], "year": 2024, "doi": "",
                           "relevance": "direct", "relevance_reason": "比较组织派工",
                           "abstract_summary": excerpt * 5, "abstract_excerpt": excerpt,
                           "abstract_locator": "摘要", "metadata_url": url, "abstract_url": url})
            events.append(_native_event(url, f"search_{number}", excerpt))
        write(folder / "login_status.json", {"chatgpt": True})
        write(folder / "response.json", {"papers": papers, "unverified": [],
              "search_notes": [f"THEORY|时间边界|{papers[0]['abstract_url']}|组织规则约束时间"]})
        (folder / "events.jsonl").write_text("\n".join(events), encoding="utf-8")
        return 0
    return invoke


def _material_report(work, task, *, run_entry=False):
    question = task["question"]
    directory = work / "qualitative/attempt_001"
    material = {"url": "https://example.org/interview", "path": "online_qualitative",
                "kind": "actor_statement", "locator": "paragraph 3", "access": "public",
                "date": "2024", "subject": "worker", "context": "urban workplace",
                "relation": "dispatch", "limits": "single account"}
    receipt = directory / "material_receipt.json"
    material_id = digest(material)[:16]
    if run_entry:
        import qual_materials

        def collect_fixture(executable, folder, prompt, schema, **kwargs):
            write(folder / "response.json", {"materials": [material], "search_notes": [], "gaps": []})
            (folder / "events.jsonl").write_text(
                _native_event(material["url"], "web_1", "Synthetic public statement"), encoding="utf-8")
            return 0

        conversion = work / "conversion_input.json"
        write(conversion, {"core_question": question, "prior_question": "How is time allocated?",
                           "new_question": question, "theoretical_concern": "Time autonomy",
                           "reason_for_conversion": "Compare contrasting accounts", "framework": "Workplace rules",
                           "literature": "Synthetic abstracts", "context": "Public workplace accounts"})
        argv = ["qual_materials.py", "--run", str(work), "--attempt", directory.name,
                "--conversion", str(conversion)]
        with patch.object(sys, "argv", argv), patch.object(qual_materials, "cli_executable", return_value="unused"), patch.object(
                qual_materials, "invoke", side_effect=collect_fixture), redirect_stdout(StringIO()):
            qual_materials.main()
        material_id = load(receipt)["materials"][0]["material_id"]
    else:
        write(directory / "conversion.json", {"new_question": question})
        write(directory / "response.json", {"materials": [material], "search_notes": [], "gaps": []})
        raw_event = directory / "events.jsonl"
        raw_event.write_text(_native_event(material["url"], "web_1", "First-person statement"), encoding="utf-8")
        material_id = digest(material)[:16]
        receipt = directory / "material_receipt.json"
        write(receipt, {"run_id": work.name, "status": "pending_independent_review", "tool_events": 1,
                        "conversion_sha256": digest(load(directory / "conversion.json")),
                        "events_sha256": staged_topic.sha(raw_event),
                        "response_sha256": staged_topic.sha(directory / "response.json"),
                        "materials": [dict(material, event_id="web_1", material_id=material_id)],
                        "excluded": [], "notes": [], "gaps": [],
                        "formal_eligible": False, "material_kind": "qualitative_empirical"})
    paths = {name: {"status": "not_applicable", "reason": "Outside this design"} for name in staged_topic.PATHS}
    paths["online_qualitative"] = {"status": "ready", "reason": "Located public account", "access": "verified",
                                   "search_attempt": directory.name, "receipt_sha256": staged_topic.sha(receipt),
                                   "materials": [material_id], "approach": "public_text"}
    return {"outcome": "pass", "question": question, "design": "Compare publicly documented processes",
            "research_case": {"core_question": question, "context": "Workplaces in public accounts",
                              "hypotheses_or_propositions": ["Dispatch rules can limit time gains"]},
            "method_assessment": {"paths": paths, "selected": "online_qualitative"},
            "model": "gpt-6.2-sol", "invocation_id": "light-review-1", "evidence_sha256": task["evidence_sha256"],
            "light_review": {"worth_writing": {"conclusion": "Worth comparing dispatch rules"},
                             "material_support": {"conclusion": "Sufficient for a bounded comparison"},
                             "conclusion_limits": {"conclusion": "No prevalence or causal estimate"}}}


class LightReviewTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        running = patch("staged_topic.run_mode.RUNS", self.base / "runs")
        running.start()
        self.addCleanup(running.stop)
        self.work = self.base / "runs" / "light_run"
        self.state = self.work / "staged_topic.json"

    def cli(self, command, *args, run_id="light_run"):
        with patch.object(sys, "argv", ["staged_topic.py", command, run_id, *map(str, args)]), redirect_stdout(StringIO()) as out:
            staged_topic.main()
        if command != "init":
            return json.loads(out.getvalue())
        # These single-journal receipts exercise the historical unsegmented contract.
        path = self.work.parent / run_id / "staged_topic.json"
        write(path, {key: val for key, val in load(path).items() if key != "literature_tracks"})

    def submit(self, command, packet):
        path = self.base / f"{command}.json"
        write(path, packet)
        return self.cli(command, "--report", path)

    def literature(self, phase, offset, *, run_id="light_run"):
        with patch("codex_literature.cli_executable", return_value="unused"), \
             patch("codex_literature.invoke", side_effect=_native_literature(offset)):
            return self.cli(phase, run_id=run_id)

    def external_batch(self, phase, offset, journal, count):
        source = self.base / f"input_{phase}_{offset}"
        source.mkdir()
        _native_literature(offset, journal, count)(None, source, None, None)
        batch = load(source / "response.json")
        snapshots = []
        for index, paper in enumerate(batch["papers"]):
            path = source / f"snapshot_{index}.txt"
            path.write_text(paper["abstract_excerpt"] + " 时间边界 组织规则约束时间", encoding="utf-8")
            snapshots.append({"url": paper["abstract_url"], "file": path.name, "sha256": staged_topic.sha(path)})
        report = source / "external_batch.json"
        write(report, dict(batch, snapshots=snapshots))
        return report

    def external_literature(self, phase, offset, *, journal="社会学研究", count=5, resume=False):
        report = self.external_batch(phase, offset, journal, count)
        return self.cli(phase, "--external-batch", report, *(["--resume"] if resume else []))

    def test_formal_search_uses_5_plus_35_with_independent_counts(self):
        work = self.base / "formal"
        work.mkdir()
        state = {"run_id": work.name, "mode": "formal", "status": "initial",
                 "theme": "Formal fixture", "literature_tracks": True}
        en = "American Journal of Sociology"
        for phase, offset, journal, count, resume in (
                ("initial", 0, "社会学研究", 3, False), ("initial", 10, en, 2, True)):
            staged_topic.search(work, state, phase, resume,
                                external=self.external_batch(phase, offset, journal, count))
        self.assertEqual(state["status"], "preliminary_review")
        state.update(status="supplemental", initial_sha256=digest(load(work / "initial/literature_matrix.json")))
        staged_topic.search(work, state, "supplemental", False,
                            external=self.external_batch("supplemental", 20, "社会学研究", 22))
        self.assertEqual(state["latest_search"]["tracks"]["en"]["deficit"], 13)
        result = staged_topic.search(work, state, "supplemental", True,
                                     external=self.external_batch("supplemental", 50, en, 13))
        self.assertEqual((result["count"], result["status"]), (40, "final_review"))
        self.assertTrue(staged_topic.evidence_hash(work, state, work / "merged_literature.json",
                                                  work / "initial/theories.json"))

    def test_synthetic_formal_light_same_run_from_exploration_through_export(self):
        version = self.base / "v009_第9版"
        version.mkdir()
        real_version = staged_topic.VERSION
        for name in ("sociology_review.md", "search_prompt.txt"):
            (version / name).write_bytes((real_version / name).read_bytes())

        def cli(command, *args):
            with patch.object(sys, "argv", ["staged_topic.py", command, "synthetic_formal",
                                           "--mode", "formal", *map(str, args)]), redirect_stdout(StringIO()) as out:
                staged_topic.main()
            return json.loads(out.getvalue()) if command != "init" else None

        def review(report):
            path = self.base / "formal_review.json"
            folder = version / "runs_candidate/synthetic_formal" / report["invocation_id"]
            write(folder / "request.json", cli("prepare"))
            write(folder / "response.json", report)
            provider = folder / "provider_receipt.json"
            write(provider, {"type": "external_agent", "status": "completed", "role": "topic_review",
                             "provider": "synthetic", "model": report["model"], "invocation_id": report["invocation_id"],
                             "request_file": "request.json", "request_sha256": staged_topic.sha(folder / "request.json"),
                             "response_sha256": staged_topic.sha(folder / "response.json")})
            write(path, dict(report, provider_receipt={"path": f"{folder.name}/{provider.name}",
                                                      "sha256": staged_topic.sha(provider)}))
            return cli("review", "--report", path)

        def strict_report(task, report, ident, outcome):
            assessment = {key: {"judgment": "pass", "reason": "Synthetic stage evidence"}
                          for key in ("value", "increment", "theory", "feasibility", "evidence")}
            assessment["increment"].update(kind="mechanism", basis="substantive")
            assessment["development"] = {"disposition": "proceed", "reason": "Synthetic decision",
                                         "research_question": task["question"]}
            return dict(report, outcome=outcome, invocation_id=ident, evidence_sha256=task["evidence_sha256"],
                        model="gpt-6.2-sol", reason="Synthetic test only", academic_value="pass",
                        data_feasibility="pass", sociology_review=assessment,
                        topic_reasoning=packet["topic_reasoning"])

        with patch.object(staged_topic, "VERSION", version), patch.object(
                staged_topic.run_mode, "CONTROL", self.base / "v007_第7版"):
            cli("init", "--theme", "Commute", "--research-route", "B", "--review-policy", "light")
            work = version / "runs_candidate/synthetic_formal"
            packet = _sample_research_packet(work)
            report_path = self.base / "exploration.json"
            write(report_path, packet)
            cli("research", "--report", report_path)
            cli("initial", "--external-batch", self.external_batch("initial", 0, "社会学研究", 3))
            result = cli("initial", "--resume", "--external-batch",
                         self.external_batch("initial", 10, "American Journal of Sociology", 2))
            self.assertEqual(result["status"], "preliminary_review")
            task = cli("prepare")
            self.assertIn("independent_sociology_review", task)
            initial = {"question": task["question"]}
            self.assertEqual(review(strict_report(task, initial, "synthetic-initial", "academic_pass"))["status"],
                             "design_review")
            task = cli("prepare")
            self.assertIn("research_method_options", task)
            design = _material_report(work, task, run_entry=True)
            self.assertEqual(review(strict_report(task, design, "synthetic-design", "pass"))["status"],
                             "supplemental")
            cli("supplemental", "--external-batch", self.external_batch("supplemental", 20, "社会学研究", 22))
            result = cli("supplemental", "--resume", "--external-batch",
                         self.external_batch("supplemental", 50, "American Journal of Sociology", 13))
            self.assertEqual((result["count"], result["status"]), (40, "final_review"))
            task = cli("prepare")
            self.assertIn("formal_review_requirements", task)
            self.assertIn("light_review_questions", task)
            self.assertEqual(review(strict_report(task, design, "synthetic-final", "pass"))["status"], "s08_ready")
            self.assertEqual(cli("s08")["status"], "frozen")
            self.assertFalse(load(work / "s08_topic.json")["formal_eligible"])
            import qual_materials
            from framework import DIMENSION_FIELDS, FRAMEWORK_CONTEXT

            literature = load(work / "merged_literature.json")
            article_id = literature["rows"][0]["article_id"]
            question = task["question"]
            dimension = dict.fromkeys((*DIMENSION_FIELDS, "conditions", "intermediate_reasoning",
                                      "observable", "counterevidence"), "Synthetic reasoning")
            dimension.update(id="D1", name="Workplace rules", theory_source_ids=[article_id])
            framework = dict.fromkeys(FRAMEWORK_CONTEXT, "Synthetic framework")
            reading = dict.fromkeys(("question", "explanation", "finding", "conditions", "boundary",
                                     "theoretical_relationship", "use"), "Synthetic abstract")
            reading["claims"] = [{"kind": "source", "claim": "Rules may constrain time",
                                  "locator": "Abstract", "reading": "abstract"}]
            unit = {"claim": "Conditional account", "relation": "Qualifies the observed pattern",
                    "new_understanding": "Workplace conditions", "role": "Directs comparison",
                    "source_ids": [article_id]}
            framework.update(core_question=question, core_readings={article_id: reading}, dimensions=[dimension],
                             review_synthesis="Distinguish rules from competing time-budget explanations.",
                             review_paths=[{"question": question, "explanation": "Compare rules",
                                            "open_question": "What conditions matter?", "source_ids": [article_id],
                                            "argument_units": [unit]}])
            framework_path = work / "framework_input.json"
            write(framework_path, framework)
            theory = work / "synthetic_theory_review"
            request = theory_review_request(work, framework)
            write(theory / "request.json", request)
            write(theory / "response.json", {"decision": "pass", "reason": "Synthetic evidence fixture"})
            write(theory / "provider_receipt.json", {
                "type": "external_agent", "status": "completed", "role": "theory_review",
                "provider": "synthetic", "model": "offline-fixture", "invocation_id": "synthetic-theory",
                "request_file": "request.json", "request_sha256": staged_topic.sha(theory / "request.json"),
                "response_sha256": staged_topic.sha(theory / "response.json"),
            })

            def collect_fixture(executable, folder, prompt, schema, **kwargs):
                previous = load(work / "qualitative/attempt_001/response.json")
                write(folder / "response.json", previous)
                (folder / "events.jsonl").write_text(
                    _native_event(previous["materials"][0]["url"], "directed-1", "Synthetic directed search"),
                    encoding="utf-8")
                return 0

            def materials_cli(*args, attempt="attempt_001"):
                with patch.object(sys, "argv", ["qual_materials.py", "--run", str(work), "--attempt", attempt,
                                               *map(str, args)]), redirect_stdout(StringIO()):
                    qual_materials.main()

            with patch.object(qual_materials, "cli_executable", return_value="unused"), patch.object(
                    qual_materials, "invoke", side_effect=collect_fixture):
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    materials_cli("--conversion", work / "conversion_input.json", "--framework", framework_path)
                materials_cli("--conversion", work / "conversion_input.json", "--framework", framework_path,
                              "--theory-review", theory)
            directory = work / "qualitative_framework/attempt_001"
            receipt = load(directory / "material_receipt.json")
            finding_path = work / "synthetic_findings.json"
            write(finding_path, [{"dimension_id": "D1", "status": "tentative", "conclusion": "Conditional rule",
                                  "boundary": "Synthetic case", "unresolved": "Frequency unknown",
                                  "alternatives": "Time budget", "evidence": [{
                                      "material_id": receipt["materials"][0]["material_id"], "relation": "support",
                                      "reason": "Recorded conditions"}]}])
            materials_cli("--matrix", finding_path)
            self.assertTrue((directory / "analysis_matrix.json").is_file())
            self.assertEqual(binding(work, directory)["specific_question"], question)
            original_binding = binding(work, directory)
            framework = dict(framework, dimensions=[dict(dimension, proposition="Synthetic revised condition")])
            write(framework_path, framework)
            with patch.object(qual_materials, "cli_executable", return_value="unused"), patch.object(
                    qual_materials, "invoke", side_effect=collect_fixture):
                revision_args = ("--conversion", work / "conversion_input.json", "--framework", framework_path,
                                 "--theory-review", theory, "--revises-attempt", "attempt_001")
                with self.assertRaisesRegex(ValueError, "Theory review must independently bind"):
                    materials_cli(*revision_args, attempt="attempt_002")
                write(theory / "request.json", theory_review_request(work, framework))
                record = load(theory / "provider_receipt.json")
                record.update(invocation_id="synthetic-theory-revised",
                              request_sha256=staged_topic.sha(theory / "request.json"))
                write(theory / "provider_receipt.json", record)
                materials_cli(*revision_args, attempt="attempt_002")
            directory = work / "qualitative_framework/attempt_002"
            receipt = load(directory / "material_receipt.json")
            self.assertEqual(receipt["revises_attempt"], "attempt_001")
            materials_cli("--matrix", finding_path, attempt="attempt_002")
            self.assertNotEqual(binding(work, directory)["framework_sha256"], original_binding["framework_sha256"])
            self.assertEqual(load(directory / "analysis_matrix.json")["framework_sha256"], digest(framework))
            from question_binding import require_current_theory
            with self.assertRaisesRegex(ValueError, "supersedes this writing input"):
                require_current_theory(work, directory.with_name("attempt_001"))

            import resume_writing
            from writing_plan import CASE_FIELDS, FRAMEWORK_FIELDS

            material_id = receipt["materials"][0]["material_id"]
            sources = {
                article_id: {"kind": "literature", "label": "Synthetic abstract", "locator": "Abstract"},
                material_id: {"kind": "empirical", "label": "Synthetic account", "locator": "Paragraph 3"},
                "T_" + digest(load(work / "initial/theories.json")[0])[:20]:
                    {"kind": "theory", "label": "Synthetic classical source", "locator": "Theory record"},
            }
            chapters = []
            for key, title, functions in (
                    ("problem", "问题与分析框架", ["problem", "literature", "framework", "method"]),
                    ("analysis", "经验比较", ["analysis"]), ("conclusion", "结论讨论", ["conclusion"])):
                section = dict.fromkeys(("title", "task", "question", "prior_understanding", "argument",
                                         "evidence_use", "bridge"), "Synthetic section task")
                section.update(title="论证任务", source_ids=list(sources),
                               paragraphs=["Explain the scope and compare the recorded evidence"])
                chapter = {field: section[field] for field in
                           ("task", "question", "prior_understanding", "argument", "evidence_use", "bridge")}
                chapter.update(id=key, title=title, contribution="Answer the frozen question", functions=functions,
                               dimension_ids=["D1"] if key == "analysis" else [], sections=[section])
                chapters.append(chapter)
            plan = {"answer_strategy": "Compare the observed boundaries with the conditional proposition",
                    "sources": sources, "framework": dict.fromkeys(FRAMEWORK_FIELDS, "Synthetic framework"),
                    "case": dict.fromkeys(CASE_FIELDS, "Synthetic cases"), "chapters": chapters}

            def invoke_plan(command, *, input, cwd, stdout, **kwargs):
                from types import SimpleNamespace
                request = json.loads(input)
                stage = cwd.parent.name
                if stage == "initial_matrix_review":
                    from writing_request_context import compact_request
                    original = load(directory / "analysis_matrix.json")
                    projected = compact_request(stage, {"instruction": "", "inputs": {
                        "matrix": original, "framework": request["inputs"]["framework"]}})["inputs"]["matrix"]
                    self.assertEqual(request["inputs"]["matrix"], projected)
                    self.assertEqual([row["evidence"] for row in projected["rows"]],
                                     [row["evidence"] for row in original["rows"]])
                    answer = {"decision": "pass", "reason": "Synthetic evidence suffices for this comparison"}
                elif stage == "plan_0":
                    from question_binding import evidence_digest
                    self.assertEqual(request["inputs"]["theory_review"]["original_request_sha256"],
                                     evidence_digest(theory_review_request(work, framework)))
                    self.assertNotIn("literature", request["inputs"]["theory_review"]["request"])
                    answer = plan
                else:
                    self.assertEqual(stage, "plan_review_0")
                    self.assertNotIn("plan", request["inputs"])
                    self.assertEqual(request["inputs"]["plan_input"]["core_readings"], framework["core_readings"])
                    answer = {"decision": "pass", "reason": "Synthetic plan corresponds to the matrix"}
                write(cwd / "response.json", answer)
                for event in ({"type": "thread.started", "thread_id": f"synthetic-{stage}"},
                              {"type": "turn.completed"}):
                    stdout.write((json.dumps(event) + "\n").encode())
                return SimpleNamespace(returncode=0)

            with patch.object(resume_writing, "cli_executable", return_value="unused"), patch.object(
                    resume_writing, "cli_environment", return_value={}), patch.object(
                    resume_writing, "login_probe", return_value={"chatgpt": True}), patch.object(
                    resume_writing.subprocess, "run", side_effect=invoke_plan):
                status = resume_writing.resume(work, directory, work / "matrix_independent_review.json")
            self.assertEqual(status["status"], "reviewed_plan")
            self.assertEqual(status["revisions"], 1)
            write(work / "autonomous_writing_status.json", status)
            v14_tools = ROOT / "07_三稿独立写作/v014_第14版/tools"
            with patch.object(sys, "path", [str(v14_tools), *sys.path]):
                import stage07
                import qualitative07
                import s08_inputs07

            calls = []
            marker = "（模拟材料一）"
            reference = {"source_id": material_id, "marker": marker, "entry": "模拟材料一，公开叙述夹具。"}
            sentence = f"模拟叙述显示，组织规则限制时间安排{marker}。"

            def draft_provider(role, request, output):
                calls.append(role)
                if role == "review":
                    self.assertIn("模拟离线样例", request["draft"]["manuscript"])
                    first_review = calls.count("review") == 1
                    answer = {"content_sha256": request["content_sha256"],
                              "decision": "revise" if first_review else "accepted",
                              "assessment": "Synthetic review only",
                              "issues": [{"location": "2、经验比较 / 论证任务", "reason": "Clarify case limits",
                                          "action": "Add one sentence about case scope"}] if first_review else [],
                              "checks": {key: {"status": "pass", "reason": "Synthetic review"}
                                         for key in qualitative07.REVIEW_CHECKS}}
                elif request.get("section_revision"):
                    self.assertNotIn("previous_draft", request)
                    item, = request["section_revision"]
                    heading = item["heading"]
                    self.assertEqual(heading, "2、经验比较")
                    answer = {"pack_id": request["task"]["pack_id"], "authorship": "synthetic",
                              "manuscript": f"## {heading}\n" + item["body"].rstrip()
                              + "\n该模拟案例只用于核验程序衔接。",
                              "references": [reference],
                              "claims": [{"claim_id": "P1", "section": heading, "text": sentence,
                                          "claim_type": "result", "scope_limit": "模拟记录",
                                          "source_ids": [material_id], "dimension_id": "D1"}]}
                else:
                    context = request["task"]
                    if request.get("abstract_only"):
                        heading = "摘要"
                        text = f"# 模拟离线样例：通勤与时间边界\n\n## 摘要\n{sentence}\n关键词：规则；时间；组织；比较"
                    else:
                        chapter = request["chapter_only"]
                        heading = f"{request['chapter_number']}、{chapter['section']}"
                        text = f"## {heading}\n\n### 论证任务\n{sentence}"
                        budget = context["chapter_length"]["target"]
                        # Synthetic padding isolates the length contract from writing quality.
                        text += "\n" + "测" * max(0, budget - len(sentence))
                    empirical = heading == "摘要" or bool(request["chapter_only"]["matrix_results"])
                    claims = [{"claim_id": "P1", "section": heading, "text": sentence,
                               "claim_type": "result" if empirical else "direct", "scope_limit": "模拟记录",
                               "source_ids": [material_id], "dimension_id": "D1" if empirical else ""}]
                    answer = {"pack_id": context["pack_id"], "authorship": "synthetic",
                              "manuscript": text, "references": [reference], "claims": claims}
                write(output / "response.json", answer)
                write(output / "login_status.json", {"chatgpt": True})
                (output / "prompt.txt").write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
                events = [{"type": "thread.started", "thread_id": f"synthetic-v14-{len(calls)}"},
                          {"type": "turn.completed"}]
                (output / "events.jsonl").write_text("\n".join(map(json.dumps, events)), encoding="utf-8")
                return answer, qualitative07.native_receipt(output)

            planned = stage07.plan({"s08_run": str(work), "analysis_attempt": "attempt_002"})
            self.assertEqual(planned["status"], "ready", planned)
            def interrupt_second_chapter(role, request, output):
                if request.get("chapter_number") == 2:
                    output.mkdir()
                    (output / "failure.txt").write_text("Synthetic provider interruption", encoding="utf-8")
                    raise RuntimeError("Synthetic provider interruption")
                return draft_provider(role, request, output)

            interrupted = stage07.execute(planned, context={"provider": interrupt_second_chapter})
            self.assertEqual(interrupted["status"], "blocked", interrupted)
            first_chapter = Path(interrupted["attempt_path"]) / "attempt_001/chapter_001/chapter_receipt.json"
            saved_receipt = first_chapter.read_bytes()
            result = stage07.execute(planned, context={"provider": draft_provider})
            self.assertEqual(result["status"], "passed", result["feedback"])
            self.assertEqual(result["attempt_path"], interrupted["attempt_path"])
            self.assertEqual(first_chapter.read_bytes(), saved_receipt)
            self.assertEqual(calls.count("draft"), len(chapters) + 2)
            self.assertEqual([item["review"] for item in result["history"]], ["revise", "accepted"])
            with patch.object(sys, "path", [str(v14_tools), *sys.path]):
                exported = stage07.export(Path(result["attempt_path"]))
            from zipfile import ZipFile
            with ZipFile(exported["files"]["manuscript.docx"]) as docx:
                self.assertIn("该模拟案例只用于核验程序衔接。", docx.read("word/document.xml").decode("utf-8"))
            self.assertFalse(exported["formal_eligible"])
            self.assertEqual(exported["scope"], "formal_candidate")
            self.assertIn("模拟离线样例", Path(exported["files"]["manuscript.md"]).read_text(encoding="utf-8"))
            if destination := os.environ.get("SOCIOWEAVE_SYNTHETIC_REPORT_DIR"):
                destination = Path(destination)
                text = Path(exported["files"]["manuscript.md"]).read_text(encoding="utf-8")
                destination.mkdir(parents=True, exist_ok=True)
                (destination / "synthetic_formal_manuscript.md").write_text(text, encoding="utf-8")
                state = load(work / "staged_topic.json")
                write(destination / "synthetic_formal_trace.json", {
                    "scope": "synthetic_offline", "run_id": work.name, "formal_eligible": False,
                    "initial": load(work / "initial/language_tracks.json"),
                    "supplemental": load(work / "supplemental/language_tracks.json"),
                    "topic_invocations": [item["invocation_id"] for item in state["history"]],
                    "s08_sha256": staged_topic.sha(work / "s08_topic.json"),
                    "theory_invocation": "synthetic-theory-revised",
                    "collection_sha256": digest(receipt),
                    "matrix_sha256": staged_topic.sha(directory / "analysis_matrix.json"),
                    "plan_sha256": status["plan_sha256"], "plan_invocation": status["review"]["thread_id"],
                    "chapter_recovery": {"interrupted_chapter": 2, "reused_chapter": 1},
                    "writing_history": result["history"],
                    "manuscript_sha256": staged_topic.sha(Path(exported["files"]["manuscript.md"])),
                    "word_sha256": staged_topic.sha(Path(exported["files"]["manuscript.docx"])),
                })




    def ready_for_review(self, *, external=False, before_literature=False):
        self.cli("init", "--theme", "Commute", "--research-route", "B", "--review-policy", "light")
        task = self.cli("prepare")
        self.assertEqual(task["review_policy"], "light")
        self.assertNotIn("theme", task)
        self.assertIn("豆瓣、微博、知乎、贴吧、小黑盒", task["source_instruction"])
        packet = _sample_research_packet(self.work)
        for key in ("critical_actor", "critical_receipt"):
            packet["exchange"].pop(key)
        packet.pop("topic_reasoning")
        packet["exchange"]["candidate_screening"] = dict(
            candidates=[{}], selected_question=None, comparison_reason="Fixture")
        with self.assertRaisesRegex(ValueError, "traceable public firsthand observation"):
            self.submit("research", packet)
        packet["reality"]["sources"] = [
            {"url": url, "kind": "firsthand_account", "locator": "original post",
             "supports": "action sequence", "limits": "self-report",
             "context": "shorter commute", "action": "changed work schedule", "result": "shifted boundaries"}
            for url in packet["event_packet"]["sources"].values()
        ]
        packet["exchange"]["empirical_comparison"] = "Different uses of time despite shorter commutes"
        exchange = packet["exchange"]
        question = exchange["candidate_question"]
        shared = {"common_basis": "Shorter commute and changed use of time",
                  "event_ids": ["E1"]}
        first = dict(shared, question=question, mechanism="Employers can reclaim evening time",
                     explanatory_value="Explains divergence in evening boundaries",
                     decision_reason="More directly distinguishes the two cases")
        second = dict(shared, question="When does shorter commuting make midday return possible?",
                      mechanism="Reduced travel makes midday return credible",
                      explanatory_value="Explains one type of schedule change",
                      decision_reason="Explains only one of the observed outcomes")
        exchange["candidate_screening"] = dict(candidates=[first], selected_question=question,
                                               comparison_reason="Compare coverage of observed outcomes")
        with self.assertRaisesRegex(ValueError, "at least two distinct"):
            self.submit("research", packet)
        exchange["candidate_screening"]["candidates"].append(second)
        with self.assertRaisesRegex(ValueError, "common basis"):
            first["common_basis"] = ""
            self.submit("research", packet)
        first["common_basis"] = shared["common_basis"]
        first["mechanism"] = ""
        with self.assertRaisesRegex(ValueError, "mechanism"):
            self.submit("research", packet)
        first["mechanism"] = "Employers can reclaim evening time"
        self.assertIn("field_selection_instruction", task)
        with self.assertRaisesRegex(ValueError, "empirical field comparison"):
            self.submit("research", packet)
        self.assertFalse((self.work / "research_packet.json").exists())
        exchange["academic_question"] = first["academic_question"] = "Who controls time saved on commuting?"
        basis = dict(anchor_event_ids=["E1"], empirical_basis="Observed work schedule shifts",
                     social_relations="Employer and employee", empirical_tension="Competing claims on evenings",
                     mechanism_test="Compare workload and schedule rules",
                     material_limits="Schedules require independent corroboration")
        exchange["field_selection"] = dict(
            discovery_event_ids=["E1"], observation_event_ids=["E1"],
            selected_field="Shift swaps", decision_reason="Compare observed schedule control",
            feasibility="One firsthand schedule account, employer records pending",
            candidates=[dict(basis, context="Commute changes"), dict(basis, context="Shift swaps")])
        with self.assertRaisesRegex(ValueError, "field transfer requires"):
            self.submit("research", packet)
        field = exchange["field_selection"]
        field["observation_event_ids"] = ["E2"]
        field["candidates"][1]["anchor_event_ids"] = ["E2"]
        with self.assertRaisesRegex(ValueError, "existing question pair"):
            self.submit("research", packet)
        first["event_ids"] = ["E1", "E2"]
        self.assertEqual(self.submit("research", packet)["status"], "initial")
        if before_literature:
            return packet
        literature = self.external_literature if external else self.literature
        self.assertEqual(literature("initial", 0)["status"], "supplemental")
        self.assertEqual(load(self.state)["initial_sha256"],
                         digest(load(self.work / "initial/literature_matrix.json")))
        self.assertEqual(literature("supplemental", 5)["status"], "final_review")
        task = self.cli("prepare")
        self.assertEqual(task["light_review_questions"], [*staged_topic.LIGHT_QUESTIONS, "question_origin"])
        self.assertNotIn("topic_reasoning_instruction", task)
        report = _material_report(self.work, task)
        report["light_review"]["question_origin"] = {
            "verdict": "action_derived", "conclusion": "Observed divergent uses of saved time",
            "event_ids": ["E1", "E2"],
        }
        return report

    def test_funnel_preserves_three_native_receipts_and_opens_formal_review(self):
        from topic_funnel import open_formal_candidate, stage_literature

        packet = self.ready_for_review(before_literature=True)
        batch = self.base / "funnel"
        batch.mkdir()
        en = "American Journal of Sociology"
        batches = iter(((0, "社会学研究", 2), (10, en, 1),
                        (20, "社会学研究", 1), (30, en, 1)))

        def invoke(*args, **kwargs):
            return _native_literature(*next(batches))(*args, **kwargs)

        with patch("codex_literature.cli_executable", return_value="unused"), \
             patch("codex_literature.invoke", side_effect=invoke):
            screened, status = stage_literature(batch, "C01", packet)
            self.assertEqual(status, "funnel_screened")
            self.assertEqual(len(screened["literature"]["rows"]), 3)
            winner, status = stage_literature(batch, "C01", packet, winner=True)
        self.assertEqual(status, "supplemental")
        first_three = {row["article_id"] for row in screened["literature"]["rows"]}
        final_five = {row["article_id"] for row in winner["literature"]["rows"]}
        self.assertEqual(len(final_five), 5)
        self.assertTrue(first_three < final_five)
        self.assertEqual(load(batch / "screening_receipts/C01/literature_matrix.json"),
                         screened["literature"])
        selection = batch / "select"
        selection.mkdir()
        (selection / "events.jsonl").write_text(
            '{"type":"thread.started","thread_id":"independent"}\n{"type":"turn.completed"}\n',
            encoding="utf-8")
        write(selection / "result.json", {"fixture": "Independent horizontal challenge"})
        version = self.base / "v009_第9版"
        with patch.object(staged_topic, "VERSION", version), patch.object(
                staged_topic.run_mode, "research_run",
                side_effect=lambda work: load(work / "run_manifest.json")):
            formal_id, status = open_formal_candidate(winner, selection, "independent", "Test competing mechanism")
            self.assertEqual(status, "preliminary_review")
            work = version / "runs_candidate" / formal_id
            state = load(work / "staged_topic.json")
            self.assertEqual(staged_topic.verify_light_literature(work, state, "initial"),
                             winner["receipt_sha256"])
            self.assertFalse((work / "supplemental").exists())
            self.assertEqual(state["history"], [])

    def test_direct_funnel_handoff_reuses_three_and_supplements_thirty(self):
        from topic_funnel import open_formal_candidate, stage_literature

        packet = self.ready_for_review(before_literature=True)
        batch = self.base / "funnel"
        batch.mkdir()
        en = "American Journal of Sociology"
        batches = iter(((0, "社会学研究", 2), (10, en, 1)))

        def invoke(*args, **kwargs):
            return _native_literature(*next(batches))(*args, **kwargs)

        with patch("codex_literature.cli_executable", return_value="unused"), \
             patch("codex_literature.invoke", side_effect=invoke):
            record, status = stage_literature(batch, "C01", packet, round_number=1)
        self.assertEqual(status, "funnel_screened")
        selection = batch / "select"
        selection.mkdir()
        (selection / "events.jsonl").write_text(
            '{"type":"thread.started","thread_id":"independent"}\n{"type":"turn.completed"}\n',
            encoding="utf-8")
        write(selection / "result.json", {"fixture": "Independent challenge"})
        version = self.base / "v009_第9版"
        for name in ("search_prompt.txt", "sociology_review.md"):
            version.mkdir(exist_ok=True)
            (version / name).write_bytes((staged_topic.VERSION / name).read_bytes())
        with patch.object(staged_topic, "VERSION", version), patch.object(
                staged_topic.run_mode, "research_run",
                side_effect=lambda work: load(work / "run_manifest.json")):
            formal_id, status = open_formal_candidate(
                record, selection, "independent", "Competing mechanism", direct=True)
            self.assertEqual(status, "preliminary_review")
            work = version / "runs_candidate" / formal_id
            state = load(work / "staged_topic.json")
            self.assertEqual(len(load(work / "initial/literature_matrix.json")["rows"]), 3)
            self.assertEqual(staged_topic.track_allocation(state, "supplemental"), {"zh": 19, "en": 11})
            with self.assertRaisesRegex(ValueError, "Search not authorized"):
                staged_topic.search(work, state, "supplemental", False)
            # Supply the post-review state to isolate the production search contract.
            state["status"] = "supplemental"
            first = staged_topic.search(work, state, "supplemental", False,
                external=self.external_batch("supplemental", 20, "社会学研究", 19))
            self.assertEqual(first["status"], "supplemental")
            second = staged_topic.search(work, state, "supplemental", True,
                external=self.external_batch("supplemental", 50, en, 11))
            self.assertEqual((second["count"], second["status"]), (33, "final_review"))
            self.assertEqual(staged_topic.verify_light_literature(work, state, "initial"),
                             record["receipt_sha256"])

    def test_external_tracks_preserve_language_deficits_and_cross_phase_dedup(self):
        self.cli("init", "--theme", "Commute", "--research-route", "B", "--review-policy", "light")
        state = load(self.state)
        manifest = load(self.work / "run_manifest.json")
        for key in ("firsthand_observation", "candidate_screening", "field_selection"):
            state.pop(key)
            manifest.pop(key)
        write(self.work / "run_manifest.json", manifest)
        state["literature_tracks"] = True
        write(self.state, state)
        packet = _sample_research_packet(self.work)
        for key in ("critical_actor", "critical_receipt"):
            packet["exchange"].pop(key)
        packet.pop("topic_reasoning")
        self.submit("research", packet)
        self.assertEqual(self.cli("prepare")["next_track"], "zh")
        self.assertEqual(self.external_literature("initial", 0)["status"], "initial")
        self.assertEqual(self.cli("prepare")["next_track"], "en")
        self.assertEqual(self.cli("prepare")["tracks"]["en"]["deficit"], 2)
        en = "American Sociological Review"
        self.assertEqual(self.external_literature("initial", 30, journal=en, count=2, resume=True)["status"],
                         "supplemental")
        first = self.external_literature("supplemental", 1)
        self.assertEqual(first["status"], "supplemental")
        tracks = self.cli("prepare")["tracks"]
        self.assertEqual(tracks["zh"]["unique_added"], 1)
        self.assertEqual(tracks["zh"]["deduplicated_or_conflicting"], 4)
        self.external_literature("supplemental", 40, journal=en, count=2, resume=True)
        self.assertEqual(self.cli("prepare")["next_track"], "zh")
        self.assertEqual(self.external_literature("supplemental", 7, count=2, resume=True)["status"],
                         "final_review")
    def test_incomparable_observations_close_before_literature(self):
        self.cli("init", "--theme", "Exploration", "--research-route", "B", "--review-policy", "light")
        packet = _sample_research_packet(self.work)
        screening = dict(candidates=[], selected_question=None,
                         comparison_reason="The cases have no comparable action or outcome")
        packet["exchange"]["candidate_screening"] = screening
        self.assertEqual(self.submit("research", packet)["status"], "exploration_closed")
        self.assertEqual(self.cli("prepare")["candidate_screening"], screening)
        with self.assertRaises(ValueError):
            self.cli("initial")
        self.assertFalse((self.work / "initial").exists())

    def test_light_end_to_end_and_question_binding(self):
        report = self.ready_for_review()
        origin = report["light_review"]["question_origin"]
        origin["verdict"] = "news_framed"
        with self.assertRaisesRegex(ValueError, "Revise the question"):
            self.submit("review", report)
        origin["verdict"] = "action_derived"
        self.assertEqual(self.submit("review", report)["status"], "s08_ready")
        self.assertEqual(self.cli("s08")["status"], "frozen")
        frozen = load(self.work / "s08_topic.json")
        self.assertEqual(frozen["review_sha256"], digest(report))
        self.assertEqual(len(load(self.state)["history"]), 1)
        directory = self.work / "qualitative_framework/attempt_001"
        write(directory / "framework.json", {"core_question": report["question"]})
        write(directory / "conversion.json", {"new_question": report["question"], "core_question": report["question"]})
        for name in ("events.jsonl", "response.json"):
            (directory / name).write_text("later framework evidence", encoding="utf-8")
        write(directory / "material_receipt.json", {"run_id": self.work.name, "phase": "framework_collection",
              "framework_sha256": digest(load(directory / "framework.json")),
              "conversion_sha256": digest(load(directory / "conversion.json")),
              "events_sha256": staged_topic.sha(directory / "events.jsonl"),
              "response_sha256": staged_topic.sha(directory / "response.json")})
        self.assertEqual(binding(self.work, directory)["specific_question"], report["question"])

    def test_light_rechecks_external_snapshot_at_freeze(self):
        report = self.ready_for_review(external=True)
        self.assertEqual(self.submit("review", report)["status"], "s08_ready")
        snapshot = self.work / "supplemental/batch_001/snapshot_0.txt"
        original = snapshot.read_bytes()
        snapshot.write_bytes(original + b" changed")
        with self.assertRaisesRegex(ValueError, "supplemental literature receipt"):
            self.cli("s08")
        snapshot.write_bytes(original)
        self.assertEqual(self.cli("s08")["status"], "frozen")

    def test_light_pending_materials_cannot_freeze(self):
        report = self.ready_for_review()
        report["outcome"] = "materials_pending"
        report["light_review"]["material_support"]["conclusion"] = "Access still needs verification"
        report["method_assessment"]["selected"] = None
        report["method_assessment"]["paths"]["online_qualitative"] = {"status": "unknown", "reason": "Access unclear"}
        self.assertEqual(self.submit("review", report)["status"], "materials_pending")
        self.assertEqual(self.cli("prepare")["evidence_sha256"], report["evidence_sha256"])
        with self.assertRaisesRegex(ValueError, "final positive"):
            self.cli("s08")
        self.assertFalse((self.work / "s08_topic.json").exists())

    def test_light_requires_three_conclusions_and_overlap_location(self):
        report = self.ready_for_review()
        with self.assertRaisesRegex(ValueError, "conclusion_limits"):
            self.submit("review", dict(report, light_review=dict(report["light_review"], conclusion_limits={})))
        worth = report["light_review"]["worth_writing"]
        worth["basis"] = "overlap"
        report["outcome"] = "increment"
        with self.assertRaisesRegex(ValueError, "near-neighbor"):
            self.submit("review", report)
        worth["neighbors"] = [{"url": "https://example.org/paper", "locator": "section 3",
                               "claim": "Shared mechanism", "scope": "Same institutional setting",
                               "reading": "relevant_body"}]
        self.assertEqual(self.submit("review", report)["status"], "S05")

    def test_light_rejects_forged_material_and_literature_at_review_and_freeze(self):
        report = self.ready_for_review()
        receipt_path = self.work / "qualitative/attempt_001/material_receipt.json"
        original = receipt_path.read_bytes()
        forged = load(receipt_path)
        forged["materials"][0]["url"] = "https://example.org/never-seen"
        write(receipt_path, forged)
        decision = report["method_assessment"]["paths"]["online_qualitative"]
        decision["receipt_sha256"] = staged_topic.sha(receipt_path)
        with self.assertRaisesRegex(ValueError, "original source receipt"):
            self.submit("review", report)
        receipt_path.write_bytes(original)
        decision["receipt_sha256"] = staged_topic.sha(receipt_path)

        merged = self.work / "merged_literature.json"
        original = merged.read_bytes()
        write(merged, dict(load(merged), rows=[]))
        with self.assertRaisesRegex(ValueError, "merged literature changed"):
            self.submit("review", report)
        merged.write_bytes(original)
        self.submit("review", report)
        for relative, error in (
                ("initial/batch_001/events.jsonl", "initial literature receipt"),
                ("supplemental/batch_001/response.json", "supplemental literature receipt"),
                ("qualitative/attempt_001/events.jsonl", "raw evidence has changed"),
                ("event_comparison.json", "event comparison changed")):
            with self.subTest(relative=relative):
                path = self.work / relative
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                if relative == "event_comparison.json":
                    write(path, dict(load(path), run_id="different"))
                with self.assertRaisesRegex(ValueError, error):
                    self.cli("s08")
                self.assertFalse((self.work / "s08_topic.json").exists())
                path.write_bytes(original)
        self.assertEqual(self.cli("s08")["status"], "frozen")

    def test_policy_binding_and_standard_compatibility(self):
        for args in (("--research-route", "A"),):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.cli("init", "--theme", "Commute", "--review-policy", "light", *args)
        self.cli("init", "--theme", "Commute", "--research-route", "B", "--review-policy", "light")
        with self.assertRaises(FileExistsError):
            self.cli("init", "--theme", "Commute", "--research-route", "B")
        with redirect_stdout(StringIO()), patch("sys.stderr", StringIO()), self.assertRaises(SystemExit):
            self.cli("prepare", "--review-policy", "standard")
        state = load(self.state)
        state.pop("review_policy")
        write(self.state, state)
        with self.assertRaisesRegex(ValueError, "policy changed"):
            self.cli("prepare")

        self.cli("init", "--theme", "Commute", run_id="standard_a")
        path_a = self.work.parent / "standard_a/staged_topic.json"
        self.assertEqual(load(path_a)["review_policy"], "standard")
        for legacy in (False, True):
            if legacy:
                standard_a = load(path_a)
                standard_a.pop("review_policy")
                write(path_a, standard_a)
            task = self.cli("prepare", run_id="standard_a")
            self.assertEqual(task["status"], "reality")
            self.assertIn("independent_sociology_review", task)
            self.assertNotIn("6.0B light", task["independent_sociology_review"])

        self.cli("init", "--theme", "Commute", "--research-route", "B", run_id="standard_b")
        work_b = self.work.parent / "standard_b"
        standard_b = load(work_b / "staged_topic.json")
        standard_b.pop("review_policy")
        packet = _sample_research_packet(work_b)
        record_research(work_b, standard_b, packet)
        write(work_b / "staged_topic.json", standard_b)
        self.assertEqual(self.literature("initial", 0, run_id="standard_b")["status"], "preliminary_review")
        self.assertIn("topic_reasoning_instruction", self.cli("prepare", run_id="standard_b"))


class ResearchRouteBTest(unittest.TestCase):
    def test_route_b_rejects_unknown_mode_and_prepares_exploration(self):
        with self.assertRaisesRegex(ValueError, "Invalid research mode"):
            init("route_b_formal_reject", "formal_candidate", "theme", research_route="B")

        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            work = Path(folder)
            state = {"run_id": "b_test", "theme": "Commute", "research_route": "B",
                     "status": "research_exploration"}
            with patch("staged_topic.run_mode.verified_run", return_value=_fake_manifest()):
                task = prepare(work, state)
            self.assertEqual(task["research_route"], "B")
            self.assertEqual(task["status"], "research_exploration")
            self.assertIn("workload", task)

    def test_formal_light_initialization_keeps_formal_workload_and_allocation(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            allocation = {"reason": "Cross-national comparison", "initial": {"zh": 2, "en": 3},
                          "supplemental": {"zh": 17, "en": 18}}
            with patch.object(staged_topic, "VERSION", root / "v009_第9版"), patch.object(
                    staged_topic.run_mode, "CONTROL", root / "v007_第7版"):
                work = init("formal_light", "formal", "Comparison", research_route="B",
                            review_policy="light", allocation=allocation)
                state = load(work / "staged_topic.json")
                manifest = staged_topic.run_mode.research_run(work)
                self.assertEqual(manifest["run_mode"], "formal")
                self.assertEqual(prepare(work, state)["review_policy"], "light")
                self.assertEqual(staged_topic.track_allocation(state, "supplemental"), {"zh": 17, "en": 18})
                self.assertFalse(manifest["formal_eligible"])

    def test_formal_prepare_rejects_removed_or_changed_allocation(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            root = Path(folder)
            allocation = {"reason": "Cross-national comparison", "initial": {"zh": 2, "en": 3},
                          "supplemental": {"zh": 17, "en": 18}}
            with patch.object(staged_topic, "VERSION", root / "v009_第9版"), patch.object(
                    staged_topic.run_mode, "CONTROL", root / "v007_第7版"), patch.object(
                    sys, "argv", ["staged_topic.py", "prepare", "formal_light", "--mode", "formal"]):
                work = init("formal_light", "formal", "Comparison", research_route="B",
                            review_policy="light", allocation=allocation)
                state_path = work / "staged_topic.json"
                state = load(state_path)
                with redirect_stdout(StringIO()):
                    staged_topic.main()
                for tampered in (None, dict(allocation, reason="Altered reason")):
                    with self.subTest(allocation=tampered):
                        modified = dict(state)
                        if tampered is None:
                            del modified["literature_allocation"]
                        else:
                            modified["literature_allocation"] = tampered
                        write(state_path, modified)
                        with self.assertRaisesRegex(ValueError, "Literature allocation changed"):
                            staged_topic.main()

    def test_record_research_handoff_and_tamper_detection(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            work = Path(folder)
            state = {
                "run_id": "b_handoff", "theme": "Commute", "mode": "dev",
                "research_route": "B", "status": "research_exploration",
                "reality_first": True, "explanation_first": True, "issue_search": True,
                "topic_reasoning_required": True, "history": [],
            }
            packet = _sample_research_packet(work)
            record_research(work, state, packet)
            self.assertEqual(state["status"], "initial")
            self.assertTrue((work / "research_packet.json").exists())
            self.assertTrue((work / "reality.json").exists())
            self.assertTrue((work / "event_comparison.json").exists())
            self.assertTrue((work / "explanation_exchange.json").exists())
            self.assertTrue((work / "issue_plan.json").exists())

            (work / "initial").mkdir()
            write(work / "initial/literature_matrix.json", {"rows": []})
            write(work / "initial/theories.json", [])
            h1 = evidence_hash(work, state, work / "initial/literature_matrix.json", work / "initial/theories.json")
            self.assertTrue(h1)

            tampered = dict(packet, issue_plan=dict(packet["issue_plan"], issue="Tampered"))
            write(work / "research_packet.json", tampered)
            with self.assertRaisesRegex(ValueError, "Autonomous research packet changed"):
                evidence_hash(work, state, work / "initial/literature_matrix.json", work / "initial/theories.json")

    def test_record_research_rejects_bad_critical_receipt(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            work = Path(folder)
            state = {"run_id": "b_bad", "research_route": "B", "status": "research_exploration"}
            packet = _sample_research_packet(work)
            packet["exchange"]["critical_receipt"]["events_sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "receipt changed"):
                record_research(work, state, packet)

    def test_experiment_retry_supports_multiple_attempts_and_remaining_search_budget(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            work = Path(folder)
            area = work / "ab_exploration"
            area.mkdir()
            context = {"phenomenon": "test"}
            manifest = _fake_manifest(model_calls=6, search_actions=24)

            # Seed completed 01_proposal (12 search events) and 02_critique
            p1 = area / "01_proposal"
            p1.mkdir()
            ans1 = {"proposal": {"title": "p1"}, "evidence_urls": [], "academic_increment": {},
                    "feasibility": {}, "limitations": []}
            p2 = area / "02_critique"
            p2.mkdir()
            ans2 = {"objections": ["o1"], "action_required": ["a1"], "limits": ["l1"]}

            # Seed two failed 03_revision attempts (03_revision used 2 search events, 03_revision_retry used 1)
            r1 = area / "03_revision"
            r1.mkdir()
            (r1 / "events.jsonl").write_text("", encoding="utf-8")
            r2 = area / "03_revision_retry"
            r2.mkdir()
            (r2 / "events.jsonl").write_text("", encoding="utf-8")

            # Compute exact requests that run_arm expects for 01 and 02
            req1 = {
                "instruction": research_experiment.COMMON + research_experiment.TASKS["B"][0]
                + "最多 12 个原生联网事件，新增证据请逐条给出真实打开页面的 URL。",
                "context": context,
                "prior": [],
            }
            req2 = {
                "instruction": (
                    "独立反诘：以同一学术标准找最强反例，审候选与近邻能否区分及材料可行性。"
                    "只分析请求内的材料。禁止调用任何工具、读文件、执行命令或联网。"
                    "不得为自己审稿。只返回 JSON，包含 objections, action_required, limits。"
                ),
                "context": context,
                "prior": [ans1],
            }
            write(p1 / "request.json", req1)
            write(p1 / "response.json", ans1)
            (p1 / "events.jsonl").write_text("", encoding="utf-8")
            write(p1 / "accepted.json", {"thread": "t1", "usage": {}, "seconds": 1.0,
                                         "answer": ans1, "answer_sha256": digest(ans1), "search_events": 12})
            write(p2 / "request.json", req2)
            write(p2 / "response.json", ans2)
            write(p2 / "accepted.json", {"thread": "t2", "usage": {}, "seconds": 1.0,
                                         "answer": ans2, "answer_sha256": digest(ans2), "search_events": 0})

            seen_folders = []
            seen_instructions = []

            def fake_native_call(folder_arg, request_arg, *, allow_search, timeout):
                seen_folders.append(folder_arg.name)
                seen_instructions.append(request_arg["instruction"])
                ans3 = {"proposal": {"title": "p3"}, "evidence_urls": [], "academic_increment": {},
                        "feasibility": {}, "limitations": []}
                write(folder_arg / "response.json", ans3)
                (folder_arg / "events.jsonl").write_text("", encoding="utf-8")
                return {"thread": "t3", "usage": {}, "seconds": 1.0}

            def fake_evidence(path: Path):
                counts = {"01_proposal": 12, "03_revision": 2, "03_revision_retry": 1, "03_revision_retry2": 5}
                return [{}] * counts.get(path.parent.name, 0)

            with patch("research_experiment.run_mode.verified_run", return_value=manifest), \
                 patch("research_experiment.native_call", side_effect=fake_native_call), \
                 patch("research_experiment.evidence", side_effect=fake_evidence):
                research_experiment.run_arm(work, context, "B", retry=True)

            self.assertEqual(seen_folders, ["03_revision_retry2"])
            # Remaining budget = 24 - (12 + 2 + 1) = 9, so turn cap should shrink to 9
            self.assertIn("最多 9 个原生联网事件", seen_instructions[0])
            self.assertTrue((area / "summary.json").exists())


if __name__ == "__main__":
    unittest.main()
