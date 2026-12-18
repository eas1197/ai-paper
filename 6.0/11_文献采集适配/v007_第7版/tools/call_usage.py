"""Persist provider-reported usage and enforce an opt-in between-call token budget."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path


class TokenBudgetPaused(RuntimeError):
    pass


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def usage_for(path):
    result = {"invocation_id": None, "usage": None, "web_actions": 0}
    if not path.is_file():
        return result
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "thread.started":
            result["invocation_id"] = event.get("thread_id")
        elif event.get("type") == "turn.completed":
            result["usage"] = event.get("usage")
        elif event.get("type") == "item.completed" and event.get("item", {}).get("type") == "web_search":
            result["web_actions"] += 1
    return result


def totals(root):
    seen = {}
    unknown = 0
    for path in Path(root).rglob("events.jsonl"):
        row = usage_for(path)
        if not row["invocation_id"]:
            continue
        current = seen.get(row["invocation_id"])
        if current is None or (current["usage"] is None and row["usage"] is not None):
            seen[row["invocation_id"]] = row
    counts = dict(input_tokens=0, cached_input_tokens=0, output_tokens=0)
    for row in seen.values():
        usage = row["usage"]
        if not usage or type(usage.get("input_tokens")) is not int:
            unknown += 1
            continue
        for key in counts:
            value = usage.get(key)
            if type(value) is int:
                counts[key] += value
    return dict(counts, invocations=len(seen), unknown_invocations=unknown)


def enforce(path):
    limit = os.environ.get("AI_PAPER_RUN_INPUT_TOKENS")
    if limit is None:
        return
    root_name = os.environ.get("AI_PAPER_TOKEN_SCOPE")
    root = Path(root_name).resolve() if root_name else next(
        (parent for parent in Path(path).resolve().parents if (parent / "run_manifest.json").is_file()), None)
    if root is None or not Path(path).resolve().is_relative_to(root):
        raise ValueError("Token budget requires a shared scope containing the call")
    summary = totals(root)
    if summary["input_tokens"] >= int(limit):
        raise TokenBudgetPaused(
            f"token_budget_paused: {summary['input_tokens']} reported input tokens in {root}"
        )


@contextmanager
def meter(folder, *, purpose, model, payload):
    folder = Path(folder)
    enforce(folder)
    path = folder / "invocation_usage.json"
    row = {"purpose": purpose, "model": model or "subscription_default",
           "request_bytes": len(payload), "started_at": timestamp(), "status": "started"}
    path.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
    try:
        yield row
        row.setdefault("returncode", 0)
        row["status"] = "completed" if row["returncode"] == 0 else "failed"
    except Exception as error:
        row.update(status="failed", failure=type(error).__name__)
        raise
    finally:
        row.update(usage_for(folder / "events.jsonl"), finished_at=timestamp())
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, path)
