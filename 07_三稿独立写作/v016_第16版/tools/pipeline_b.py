"""CLI entrypoint for the default writing pipeline (07/v016, promoted from writing_b.3)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from ingest import DEFAULT_WORDS, default_work_dir, ingest_candidate_run, load_json, resolve_topic_run  # noqa: E402
from outline_b import build_outline_request, save_outline  # noqa: E402
from draft_b import build_draft_request, save_draft  # noqa: E402
import voice_b
from typeset_b import typeset_work_dir  # noqa: E402


def start_from_topic(
    run_id_or_path: str | Path,
    *,
    mode: str = "formal",
    work_dir: str | Path | None = None,
    analysis_attempt: str = "attempt_001",
    target_words: int = DEFAULT_WORDS,
    voice_edit: bool | None = None,
) -> dict:
    """Connect directly to a frozen upstream topic run (s08_topic.json) and prepare outline generation."""
    src = resolve_topic_run(run_id_or_path, mode=mode)
    work = Path(work_dir).resolve() if work_dir else default_work_dir(src)
    prior = load_json(work / "manifest.json") if (work / "manifest.json").is_file() else None
    manifest = ingest_candidate_run(src, work, analysis_attempt=analysis_attempt)
    voice_b.configure(work, voice_edit if voice_edit is not None else
                      (prior.get("voice_edit", False) if prior is not None else mode == "formal"))
    req = build_outline_request(work, target_words=target_words)
    return {
        "status": "outline_ready",
        "pipeline": "v016_writing_b3",
        "run_id": manifest["run_id"],
        "route": manifest["route"],
        "source_dir": str(src),
        "work_dir": str(work),
        "counts": manifest["counts"],
        "stage": req["stage"],
        "files": {
            "clean_brief": str(work / "clean_brief.json"),
            "source_ledger": str(work / "source_ledger.json"),
            "outline_request": str(work / "outline_request.json"),
        },
        "next_commands": [
            f'python socioweave.py write save-outline --work-dir "{work}" --outline-json <outline.json>',
            f'python socioweave.py write draft-request --work-dir "{work}"',
            f'python socioweave.py write save-draft --work-dir "{work}" --manuscript-md <manuscript.md> --references-json <references.json>',
            *([f'python socioweave.py write voice-run --work-dir "{work}"'] if voice_b.enabled(work) else []),
            f'python socioweave.py write typeset --work-dir "{work}"',
        ],
    }


def inspect_status(target: str | Path) -> dict:
    """Inspect current stage and next action for a writing_v016 workspace or run_id."""
    raw = Path(target)
    if raw.is_dir():
        work = raw.resolve()
    else:
        work = default_work_dir(str(target))
    if not work.is_dir():
        return {"status": "not_started", "work_dir": str(work)}

    def _exists(name: str) -> bool:
        return (work / name).is_file()

    outline_ok = _exists("outline_check.json") and load_json(work / "outline_check.json").get("status") == "passed"
    draft_ok = _exists("draft_check.json") and load_json(work / "draft_check.json").get("status") == "passed"
    typeset_ok = _exists("typeset_report.json") and load_json(work / "typeset_report.json").get("status") == "passed"

    if typeset_ok:
        stage = "typeset_passed"
    elif draft_ok and voice_b.enabled(work):
        stage = "voice_passed" if voice_b.accepted(work) else "voice_pending"
    elif draft_ok:
        stage = "draft_passed"
    elif _exists("draft_request.json"):
        stage = "draft_ready"
    elif outline_ok:
        stage = "outline_frozen"
    elif _exists("outline_request.json"):
        stage = "outline_ready"
    elif _exists("clean_brief.json"):
        stage = "ingested"
    else:
        stage = "empty"

    manifest = load_json(work / "manifest.json") if _exists("manifest.json") else {}
    return {
        "status": stage,
        "pipeline": "v016_writing_b3",
        "run_id": manifest.get("run_id", work.name),
        "route": manifest.get("route", ""),
        "source_dir": manifest.get("source_dir", ""),
        "work_dir": str(work),
        "outline_passed": outline_ok,
        "draft_passed": draft_ok,
        "typeset_passed": typeset_ok,
    }


def cmd_start(args):
    target = args.source_dir or args.s08_run or args.run_id
    if not target:
        raise SystemExit("Please provide a run_id, --source-dir, or --s08-run")
    res = start_from_topic(
        target,
        mode=args.mode,
        work_dir=args.work_dir,
        analysis_attempt=args.analysis_attempt,
        target_words=args.target_words,
        voice_edit=args.voice_edit,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_status(args):
    if args.work_dir:
        target = args.work_dir
    elif args.s08_run:
        target = default_work_dir(args.s08_run)
    elif args.run_id:
        raw = Path(args.run_id)
        target = default_work_dir(raw) if (raw.is_dir() and (raw / "s08_topic.json").is_file()) else args.run_id
    else:
        raise SystemExit("Please provide a run_id, --work-dir, or --s08-run")
    res = inspect_status(target)
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_ingest(args):
    src = resolve_topic_run(args.source_dir, mode=args.mode)
    work = Path(args.work_dir).resolve() if args.work_dir else default_work_dir(src)
    prior = load_json(work / "manifest.json") if (work / "manifest.json").is_file() else None
    result = ingest_candidate_run(src, work, analysis_attempt=args.analysis_attempt)
    voice_b.configure(work, args.voice_edit if args.voice_edit is not None else
                      (prior.get("voice_edit", False) if prior is not None else args.mode == "formal"))
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_outline_request(args):
    req = build_outline_request(args.work_dir, target_words=args.target_words)
    print(json.dumps({"status": "ready", "stage": req["stage"], "work_dir": str(Path(args.work_dir).resolve())},
                     ensure_ascii=False, indent=2))


def cmd_save_outline(args):
    payload = load_json(Path(args.outline_json))
    result = save_outline(args.work_dir, payload)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] != "passed":
        sys.exit(1)


def cmd_draft_request(args):
    req = build_draft_request(args.work_dir)
    print(json.dumps({"status": "ready", "stage": req["stage"], "work_dir": str(Path(args.work_dir).resolve())},
                     ensure_ascii=False, indent=2))


def cmd_save_draft(args):
    if args.draft_json:
        payload = load_json(Path(args.draft_json))
        md_text = payload["manuscript"]
        refs = payload["references"]
    else:
        md_text = Path(args.manuscript_md).read_text(encoding="utf-8-sig")
        refs = load_json(Path(args.references_json))
    result = save_draft(args.work_dir, md_text, refs)
    if result["status"] == "passed" and voice_b.enabled(args.work_dir):
        result["voice_request"] = voice_b.prepare(args.work_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] != "passed":
        sys.exit(1)


def cmd_voice(args):
    work = Path(args.work_dir).resolve()
    if args.command == "voice-request":
        report = voice_b.prepare(work)
    elif args.command == "voice-run":
        report = voice_b.run_native(work)
    else:
        path = Path(args.response)
        payload = load_json(path) if path.suffix.lower() == ".json" else {
            "manuscript": path.read_text(encoding="utf-8-sig")}
        report = voice_b.receive(work, payload["manuscript"], args.request_id)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report.get("status") == "needs_recovery":
        sys.exit(1)


def cmd_typeset(args):
    report = typeset_work_dir(args.work_dir, output_name=args.output_name)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="v016 默认写作流程（写作b.3）：直连选题冻结 -> 结构库出细纲 -> 语言库成文 -> 《中国社会科学》排版"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("start", help="一键承接上游已冻结选题（s08_topic.json）并生成细纲请求")
    p.add_argument("run_id", nargs="?", help="上游选题运行 ID 或目录路径")
    p.add_argument("--source-dir", help="显式指定上游选题目录")
    p.add_argument("--s08-run", help="--source-dir 兼容别名")
    p.add_argument("--mode", choices=("formal", "dev"), default="formal")
    p.add_argument("--work-dir", help="输出写作工作目录（默认 runs/writing_v016/<run_id>）")
    p.add_argument("--analysis-attempt", default="attempt_001")
    p.add_argument("--target-words", type=int, default=DEFAULT_WORDS)
    p.add_argument("--voice-edit", action=argparse.BooleanOptionalAction, default=None)
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("status", help="查看当前写作进度与下一步指令")
    p.add_argument("run_id", nargs="?", help="运行 ID 或工作目录路径")
    p.add_argument("--work-dir", help="写作工作目录")
    p.add_argument("--s08-run", help="上游运行目录（自动定位默认写作工作目录）")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("ingest", help="接入上游冻结选题并剥离后台审计字段")
    p.add_argument("--source-dir", required=True)
    p.add_argument("--mode", choices=("formal", "dev"), default="formal")
    p.add_argument("--work-dir")
    p.add_argument("--analysis-attempt", default="attempt_001")
    p.add_argument("--voice-edit", action=argparse.BooleanOptionalAction, default=None)
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("outline-request", help="生成基于结构库的细纲请求")
    p.add_argument("--work-dir", required=True)
    p.add_argument("--target-words", type=int, default=DEFAULT_WORDS)
    p.set_defaults(func=cmd_outline_request)

    p = sub.add_parser("save-outline", help="校验并冻结细纲")
    p.add_argument("--work-dir", required=True)
    p.add_argument("--outline-json", required=True)
    p.set_defaults(func=cmd_save_outline)

    p = sub.add_parser("draft-request", help="生成基于细纲和语言库的正文请求")
    p.add_argument("--work-dir", required=True)
    p.set_defaults(func=cmd_draft_request)

    p = sub.add_parser("save-draft", help="保存正文并执行纯程序底线检查")
    p.add_argument("--work-dir", required=True)
    p.add_argument("--draft-json")
    p.add_argument("--manuscript-md")
    p.add_argument("--references-json")
    p.set_defaults(func=cmd_save_draft)

    for command in ("voice-request", "voice-run", "save-voice"):
        voice_parser = sub.add_parser(command, help="全文语言统修")
        voice_parser.add_argument("--work-dir", required=True)
        if command == "save-voice":
            voice_parser.add_argument("--response", required=True)
            voice_parser.add_argument("--request-id", required=True)
        voice_parser.set_defaults(func=cmd_voice)

    p = sub.add_parser("typeset", help="按《中国社会科学》版式导出 Word 文档并校验")
    p.add_argument("--work-dir", required=True)
    p.add_argument("--output-name", default="manuscript-china_social_sciences.docx")
    p.set_defaults(func=cmd_typeset)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
