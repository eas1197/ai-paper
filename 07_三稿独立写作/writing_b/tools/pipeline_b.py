"""CLI entrypoint for the standalone writing_b pipeline."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from ingest import ingest_candidate_run, load_json  # noqa: E402
from outline_b import build_outline_request, save_outline  # noqa: E402
from draft_b import build_draft_request, save_draft  # noqa: E402
from typeset_b import typeset_work_dir  # noqa: E402


def cmd_ingest(args):
    result = ingest_candidate_run(args.source_dir, args.work_dir, analysis_attempt=args.analysis_attempt)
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
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["status"] != "passed":
        sys.exit(1)


def cmd_typeset(args):
    report = typeset_work_dir(args.work_dir, output_name=args.output_name)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="writing_b: 结构库出细纲 -> 语言库成文 -> 《中国社会科学》排版")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("ingest", help="接入上游冻结选题并剥离后台审计字段")
    p.add_argument("--source-dir", required=True)
    p.add_argument("--work-dir", required=True)
    p.add_argument("--analysis-attempt", default="attempt_001")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("outline-request", help="生成基于结构库的细纲请求")
    p.add_argument("--work-dir", required=True)
    p.add_argument("--target-words", type=int, default=13000)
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
