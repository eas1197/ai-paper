#!/usr/bin/env python3
"""SocioWeave (社研经纬) unified CLI and Python entry point.

Provides:
  - Offline end-to-end demo (`python socioweave.py demo`)
  - Topic incubator prompt & contract runner (`python socioweave.py incubate ...`)
  - Unified dispatch to core pipeline modules (`topic`, `qual`, `write`, `plan`, `validate`)
  - Built-in code & security self-audit (`python socioweave.py audit`)
"""

from __future__ import annotations

import argparse
import ast
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
V009_TOOLS = ROOT / "00_项目控制" / "v009_第9版" / "tools"
V014_TOOLS = ROOT / "07_三稿独立写作" / "v014_第14版" / "tools"
V016_TOOLS = ROOT / "07_三稿独立写作" / "v016_第16版" / "tools"

MODULE_ENTRYPOINTS = {
    "topic": V009_TOOLS / "staged_topic.py",
    "qual": ROOT / "06_数据方法与分析" / "v005_第5版" / "tools" / "qual_materials.py",
    "write": V016_TOOLS / "pipeline_b.py",
    "write-legacy": V014_TOOLS / "stage07.py",
    "plan": ROOT / "07_三稿独立写作" / "v015_第15版" / "tools" / "writing_plan.py",
    "validate": ROOT / "00_项目控制" / "v005_第5版" / "tools" / "project.py",
}


def load_incubator():
    """Import and return the topic_incubator module for third-party Python callers."""
    if str(V009_TOOLS) not in sys.path:
        sys.path.insert(0, str(V009_TOOLS))
    import topic_incubator
    return topic_incubator


def run_security_and_loc_audit() -> dict:
    """Count original Python source lines and scan AST for unsafe eval/exec calls."""
    py_files = [
        p for p in ROOT.rglob("*.py")
        if ".git" not in p.parts and "runs_dev" not in p.parts and "__pycache__" not in p.parts
    ]
    total_lines = 0
    code_lines = 0
    unsafe_calls = []
    for path in py_files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        lines = text.splitlines()
        total_lines += len(lines)
        code_lines += sum(1 for ln in lines if ln.strip() and not ln.strip().startswith("#"))
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in {"eval", "exec"}
            ):
                unsafe_calls.append({"file": str(path.relative_to(ROOT)), "line": node.lineno, "call": node.func.id})
    return {
        "python_files": len(py_files),
        "total_lines": total_lines,
        "non_empty_code_lines": code_lines,
        "unsafe_eval_exec_calls": unsafe_calls,
        "security_status": "PASS" if not unsafe_calls else "WARN",
    }


def run_offline_demo() -> int:
    """Run an offline end-to-end showcase of SocioWeave's core capabilities."""
    inc = load_incubator()
    print("=== SocioWeave (社研经纬) Offline Demo ===\n")

    # 1. Anti-narrowing gate showcase
    bad_step = {
        "trigger": "counterexample",
        "mode": "narrow_scope_only",
        "prior_question": "学校统一安排晚自习后，不同家庭背景学生的校外补习差距会缩小吗？",
        "question_changed": True,
        "revised_question": "在某省非寄宿免费公办初二中，晚自习是否缩小补习差距？",
        "reason": "排除寄宿与收费学校以减少干扰",
    }
    good_step = {
        "trigger": "merged_review",
        "mode": "absorb_as_comparison",
        "prior_question": "学校统一安排晚自习后，不同家庭背景学生的校外补习差距会缩小吗？",
        "question_changed": False,
        "revised_question": "",
        "added_explanatory_gain": "将寄宿/走读与收费/分班差异统一纳入比较设计",
        "comparison_axis": "寄宿全封闭 vs 走读；免费统一供给 vs 收费/分层编班",
        "distinguishes_explanations": True,
        "reason": "一次合并审查吸收线索，主问题保持简洁稳定",
    }
    print("[1/4] Topic Incubator & Anti-Narrowing Gate:")
    print("  - Defensive narrowing step ->", inc.validate_revision_step(bad_step))
    print("  - Single merged-review step ->", inc.validate_revision_step(good_step))
    print("  - validate_revision_steps([good_step]) ->", inc.validate_revision_steps([good_step]))

    # 2. Quantitative & qualitative card validation
    quant_card = {
        "paradigm": "quant",
        "theory_origin": "Effectively Maintained Inequality (Lucas 2001) & Great Equalizer debate",
        "verified_change": "待核实：不同学校晚自习实施前后学生七天校外补习时长记录",
        "research_question": "学校统一安排晚自习后，不同家庭背景学生的校外付费补习时间差距会缩小吗？",
        "research_design": {
            "relation_type": "moderation",
            "core_outcome": "每生每周校外付费学科补习小时数",
            "competing_explanations": [
                "校内统一督学替代家庭购买的平日补习，从而缩小阶层差距。",
                "优势家庭将补习转移到周末或借助校内分层维持学习支持优势。",
            ],
            "comparison_axis": "实施前后按家庭经济资源分层，并在寄宿/走读与免费/收费情境中对照。",
            "outcome_observation": "统一口径汇总全周（含周末与零小时）校外付费补习时长。",
        },
        "next_distinguishing_evidence": ["核对可比的实施前后七天补习记录是否覆盖周末与家庭背景。"],
        "recommendation": "adopt",
        "statements": [{"text": "家庭经济资源调节统一晚自习对全周补习时长的影响。", "kind": "testable_proposition"}],
        "explanatory_score": 5,
        "feasibility_score": 3,
    }
    print("\n[2/4] Dual-Track Card Contract & Explanatory-First Ranking:")
    print("  - Quant card valid:", inc.validate_question_card(quant_card, paradigm="quant"))
    ranked = inc.rank_cards([quant_card])
    print("  - Recommended primary:", ranked["recommended_primary"]["research_question"])

    # 3. V14 defensive-prose & academic quality check
    if str(V014_TOOLS) not in sys.path:
        sys.path.insert(0, str(V014_TOOLS))
    import stage07  # noqa: F401
    import language07
    sample_bad = "本文并不是说晚自习完全没有效果，也并不意味着家庭背景决定一切，但这只是推测，因此无法证明。"
    hits = language07.style_findings(sample_bad)
    print("\n[3/4] Writing Quality Gate (V14 L06 Defensive-Prose Detector):")
    print("  - Sample text flagged count:", len(hits), "| rules:", sorted({h.get("code") or h.get("rule_id") or "L06" for h in hits}))

    # 4. Run v009 core test suite + v016 default writing pipeline tests
    print("\n[4/4] Running Core v009 & Default v016 Writing Test Suites:")
    suite = unittest.TestSuite([
        unittest.TestLoader().discover(str(ROOT / "00_项目控制" / "v009_第9版" / "tests")),
        unittest.TestLoader().discover(str(ROOT / "07_三稿独立写作" / "v016_第16版" / "tests")),
    ])
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print(f"\nDemo Summary: {result.testsRun} core tests run, {len(result.failures)} failures, {len(result.errors)} errors.")
    return 0 if result.wasSuccessful() else 1


def dispatch_module(name: str, extra_args: list[str]) -> int:
    script = MODULE_ENTRYPOINTS[name]
    proc = subprocess.run([sys.executable, "-B", str(script), *extra_args], cwd=ROOT)
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Forward all arguments unchanged, including leading options and --help.
    if argv and argv[0] in MODULE_ENTRYPOINTS:
        return dispatch_module(argv[0], argv[1:])
    parser = argparse.ArgumentParser(
        prog="socioweave.py",
        description="SocioWeave (社研经纬) — 全自动、可追溯的社会科学知识生产与论文写作引擎",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="运行 30 秒离线全链路演示与核心回归测试")
    sub.add_parser("audit", help="统计原创代码行数并执行 AST 静态安全扫描")

    p_inc = sub.add_parser("incubate", help="生成定量/定性分轨研究问题孵化 Prompt")
    p_inc.add_argument("--topic", required=True, help="宽泛研究主题，例如：教育与阶层")
    p_inc.add_argument("--paradigm", choices=("quant", "qual"), default=None, help="指定定量或定性轨")
    p_inc.add_argument("--clue", action="append", default=[], help="现实线索或反例（可多次传入）")

    for name, desc in [
        ("topic", "转发至 v009 选题与 6.0C 单次轻审控制器 (staged_topic.py)"),
        ("qual", "转发至 06/v005 定性材料采集与证据矩阵工具 (qual_materials.py)"),
        ("write", "转发至 07/v016 默认极简写作与《中国社会科学》排版流程 (pipeline_b.py，原写作b.3)"),
        ("write-legacy", "转发至旧版 07/v014 写作引擎 (stage07.py，兼容保留)"),
        ("plan", "转发至旧版 07/v015 写作规划与章节检验工具 (writing_plan.py，兼容保留)"),
        ("validate", "转发至 TRACE 框架完整性校验工具 (project.py)"),
    ]:
        p = sub.add_parser(name, help=desc, add_help=False)
        p.add_argument("args", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    if args.command == "demo":
        return run_offline_demo()
    if args.command == "audit":
        print(json.dumps(run_security_and_loc_audit(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "incubate":
        inc = load_incubator()
        clues = args.clue or ["不同学校在寄宿/走读与收费/分班安排上存在显著差异"]
        print(inc.build_stress_test_prompt(args.topic, clues, paradigm=args.paradigm))
        return 0
    return dispatch_module(args.command, args.args)


if __name__ == "__main__":
    raise SystemExit(main())
