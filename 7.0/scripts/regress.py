"""Run original suites against disposable copies without sharing imports."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    temp = root / ".codex-task-temp"
    temp.mkdir(exist_ok=True)
    os.environ.update(
        TMP=str(temp), TEMP=str(temp), PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1", PIP_NO_INDEX="1",
    )
    results = {}
    selected = set(sys.argv[1:])
    with tempfile.TemporaryDirectory(dir=temp) as work:
        engine = Path(work) / "e"
        shutil.copytree(root / "core/engine", engine)
        suites = sorted(engine.glob('*/*/tests'))
        from history import restore
        missing = restore(root, engine)
        if missing:
            print("Unavailable historical originals:", *missing, sep="\n", flush=True)
        for suite in suites:
            if not any(suite.rglob("test*.py")):
                continue
            tag = suite.parent.parent.name[:2] + suite.parent.name[:4]
            if selected and tag not in selected:
                continue
            command = [sys.executable, "-m", "unittest", "discover", "-s", str(suite), "-v"]
            try:
                result = subprocess.run(command, cwd=engine, capture_output=True, timeout=300)
                output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
                code = result.returncode
            except subprocess.TimeoutExpired as exc:
                output = ((exc.stdout or b"") + (exc.stderr or b"")).decode("utf-8", errors="replace")
                output += "\nFAILED (suite exceeded 300 seconds)\n"
                code = 124
            (temp / (tag + ".log")).write_text(output, encoding="utf-8")
            counts = re.findall(r"Ran (\d+) tests?", output)
            summary = (output.strip().splitlines() or ["No test output"])[-1][:140]
            results[tag] = [code, counts, summary]
            print(tag, results[tag], flush=True)
    if os.environ.get('PAPER_TEST_ARCHIVE'):
        (root / 'docs/archive-regression.json').write_text(json.dumps(results, indent=2), encoding='utf8')
    elif not selected:
        (root / "docs/regression.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return int(any(result[0] for result in results.values()))


if __name__ == "__main__":
    sys.exit(main())


