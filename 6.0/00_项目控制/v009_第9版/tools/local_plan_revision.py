"""Offline verification and bounded replacement for the preserved C02 plan."""

from copy import deepcopy
from hashlib import sha256
import json

from staged_topic import run_mode

load = run_mode.load


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_native(attempt):
    request = load(attempt / "request.json")
    response = attempt / "response.json"
    record = load(attempt / "validated.json")
    events = [json.loads(line) for line in
              (attempt / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    threads = [event["thread_id"] for event in events if event["type"] == "thread.started"]
    usage = [event.get("usage") for event in events if event["type"] == "turn.completed"]
    if (threads != [record["thread_id"]] or usage != [record["usage"]]
            or not load(attempt / "login.json")["chatgpt"]
            or request["model"] != record["model"]
            or digest(response) != record["response_sha256"]
            or load(response) != record["answer"]):
        raise ValueError("Native invocation evidence differs from its validated record")
    return request, record


def verify_plan_checkpoint(area):
    generation_request, generation = verify_native(area / "plan_1/attempt_002")
    review_request, review = verify_native(area / "plan_review_1/attempt_001")
    draft = area / "draft_1"
    plan_path = draft / "plan_input.json"
    rendered = draft / "论文写作方案.md"
    manifest = load(draft / "writing_plan_review_request.json")
    reviewed = review_request["inputs"]
    plan = load(plan_path)
    matrix = (area.parent / plan["analysis_matrix"]).resolve()
    if not matrix.is_relative_to(area.parent.resolve()):
        raise ValueError("Matrix path leaves the run")
    if (reviewed["plan_input"] != plan
            or reviewed["plan"] != rendered.read_text(encoding="utf-8")
            or reviewed["plan_sha256"] != digest(rendered)
            or manifest["plan_sha256"] != digest(rendered)
            or manifest["analysis_matrix_sha256"] != digest(matrix)
            or reviewed["matrix"] != load(matrix)
            or generation_request["inputs"]["question_binding"] != plan["question_binding"]
            or generation["thread_id"] == review["thread_id"]
            or review["answer"]["decision"] != "revise"):
        raise ValueError("Historical plan or review no longer matches its evidence")
    return {
        "base_plan_sha256": digest(plan_path),
        "rendered_plan_sha256": digest(rendered),
        "matrix_sha256": digest(matrix),
        "generation_invocation": generation["thread_id"],
        "review_invocation": review["thread_id"],
        "review_response_sha256": review["response_sha256"],
    }


def destination(document, pointer):
    keys = pointer.split("/")[1:]
    parent = document
    for key in keys[:-1]:
        parent = parent[int(key)] if isinstance(parent, list) else parent[key]
    return parent, int(keys[-1]) if isinstance(parent, list) else keys[-1]


def preserve_shape(old, new):
    """Check the structural parts of the archived plan contract."""
    if type(old) is not type(new):
        return False
    if isinstance(old, str):
        return bool(new.strip())
    if isinstance(old, dict):
        return old.keys() == new.keys() and all(
            preserve_shape(old[key], new[key]) for key in old
        )
    if isinstance(old, list):
        return bool(old) == bool(new) and all(
            any(preserve_shape(example, item) for example in old) for item in new
        )
    return old == new


def merge(plan, preview, response):
    if response["base_plan_sha256"] != preview["base_plan_sha256"]:
        raise ValueError("Replacement targets a stale plan")
    if response.get("scope_expansion"):
        raise ValueError("Review requested before expanding scope")
    replacements = response["replacements"]
    if not isinstance(replacements, dict) or replacements.keys() != preview["excerpts"].keys():
        raise ValueError("Response must address every approved target exactly once")
    revised = deepcopy(plan)
    changed = []
    for pointer, value in replacements.items():
        parent, key = destination(revised, pointer)
        old = parent[key]
        if old != preview["excerpts"][pointer] or not preserve_shape(old, value):
            raise ValueError(f"Stale target or incompatible replacement: {pointer}")
        if old != value:
            parent[key] = deepcopy(value)
            changed.append(pointer)
    changed_set = set(changed)
    affected = [index for index, issue in enumerate(preview["issues"], 1)
                if changed_set.intersection(issue["targets"])]
    return revised, {"changed_paths": changed, "affected_issues": affected}


def build_recheck(plan, revised, preview, impact):
    """Provide changed text, stable evidence and immediate argument context."""
    changed = {}
    for pointer in impact["changed_paths"]:
        parent, key = destination(revised, pointer)
        changed[pointer] = {"before": preview["excerpts"][pointer], "after": parent[key]}
    chapter_ids = {
        int(pointer.split("/")[2]) for pointer in changed if pointer.startswith("/chapters/")
    }
    return {
        "instruction": (
            "Independently assess whether the listed changes resolve the original findings "
            "and remain consistent with the frozen research design and adjacent arguments. "
            "Report any broader impact with its reason and location."
        ),
        "base_plan_sha256": preview["base_plan_sha256"],
        "revised_plan_sha256": sha256(json.dumps(
            revised, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()).hexdigest(),
        "changes": changed,
        "issues": [preview["issues"][index - 1] for index in impact["affected_issues"]],
        "question_binding": plan["question_binding"],
        "chapter_sequence": preview["chapter_sequence"],
        "chapter_context": [
            {key: chapter[key] for key in ("id", "question", "argument", "bridge")}
            for index, chapter in enumerate(revised["chapters"]) if index in chapter_ids
        ],
        "source_index": preview["source_index"],
        "matrix_rows": preview["matrix_rows"],
        "material_errata": preview["material_errata"],
        "formal_eligible": preview["formal_eligible"],
        "evidence_archive": preview["evidence_archive"],
    }
