"""Bind an S08 design to the existing, evidence-backed qualitative handoff."""

import hashlib
import json
from pathlib import Path

from run_mode import digest, load


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evidence_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def theory_review_request(work, framework):
    """Describe the exact framework and source material submitted for review."""
    literature = load(work / "merged_literature.json")
    theories = load(work / "initial/theories.json")
    return {"framework": framework, "literature": literature, "theories": theories,
            "literature_sha256": evidence_digest(literature), "theories_sha256": evidence_digest(theories)}


def theory_content(framework):
    """Exclude the evidence request wording from the substantive theory comparison."""
    return dict(framework, dimensions=[
        {key: value for key, value in dimension.items() if key != "needed_material"}
        for dimension in framework["dimensions"]
    ])


def artifact_lineage(work, directory):
    """Expose hash encodings and immutable paths to a reviewer without browser calls."""
    history = []
    while True:
        framework = directory / "framework.json"
        receipt_path = directory / "material_receipt.json"
        receipt = load(receipt_path)
        events_name = "external_materials.json" if receipt.get("engine") == "external_snapshot_v1" else "events.jsonl"
        history.append({
            "framework_path": framework.relative_to(work).as_posix(),
            "framework_file_sha256": file_hash(framework),
            "framework_canonical_json_sha256": evidence_digest(load(framework)),
            "receipt_path": receipt_path.relative_to(work).as_posix(),
            "receipt_file_sha256": file_hash(receipt_path),
            "matrix_collection_sha256_equals_receipt_canonical_json_sha256": evidence_digest(receipt),
            "acquisition_events_sha256": file_hash(directory / events_name),
            "acquisition_response_sha256": file_hash(directory / "response.json"),
            "parent_receipt_sha256": receipt.get("parent_receipt_sha256"),
            "revises_attempt": receipt.get("revises_attempt"),
        })
        predecessor = receipt.get("parent_attempt") or receipt.get("revises_attempt")
        if not predecessor:
            return history
        directory = directory.parent / predecessor


def require_current_theory(work, directory):
    """Reject a writing input superseded by a newer independently reviewed theory."""
    ancestors = set()
    source = directory
    while True:
        ancestors.add(source.name)
        parent = load(source / "material_receipt.json").get("parent_attempt")
        if not parent:
            break
        source = source.parent / parent
    for path in directory.parent.glob("attempt_*/material_receipt.json"):
        receipt = load(path)
        if receipt.get("revises_attempt") in ancestors:
            binding(work, path.parent)
            raise ValueError("An independently reviewed theory revision supersedes this writing input")


def binding(work, directory):
    work, directory = Path(work).resolve(), Path(directory).resolve()
    if directory.parent != work / "qualitative_framework":
        raise ValueError("Framework is outside this run")
    frozen = load(work / "s08_topic.json")
    state = load(work / "staged_topic.json")
    framework = load(directory / "framework.json")
    conversion = load(directory / "conversion.json")
    receipt = load(directory / "material_receipt.json")
    if state.get("literature_tracks") and not receipt.get("parent_attempt"):
        from framework import validate_theory_basis
        from provider_receipts import external_receipt
        theory_context = theory_review_request(work, framework)
        validate_theory_basis(framework, theory_context["literature"], theory_context["theories"], work=work)
        theory_directory = directory / "theory_review"
        review_record, request, response = external_receipt(theory_directory, "theory_review")
        if (receipt.get("theory_review_sha256") != file_hash(theory_directory / "provider_receipt.json")
                or load(request) != theory_context
                or load(response).get("decision") != "pass"
                or review_record["invocation_id"] in {item["invocation_id"] for item in state["history"]}):
            raise ValueError("Frozen theory review differs from the pre-collection framework")
    if receipt.get("parent_attempt"):
        parent = directory.parent / receipt["parent_attempt"]
        if (parent.parent.resolve() != directory.parent or parent == directory
                or file_hash(parent / "material_receipt.json") != receipt["parent_receipt_sha256"]):
            raise ValueError("Parent material receipt changed")
        binding(work, parent)
        if theory_content(framework) != theory_content(load(parent / "framework.json")):
            raise ValueError("A material-only amendment cannot change theory; obtain a new review and collection")
        earlier = load(parent / "material_receipt.json")
        prior_rows = {row["material_id"]: row for row in earlier["materials"]}
        active = {row["material_id"]: row for row in receipt["materials"]}
        added, retired = set(receipt["added_material_ids"]), set(receipt["retired_material_ids"])
        if (not retired <= prior_rows.keys() or added & prior_rows.keys()
                or set(active) != (prior_rows.keys() - retired) | added
                or any(active[key] != prior_rows[key] for key in prior_rows.keys() - retired)
                or set(active) != {row["material_id"] for row in receipt["materials"]}
                or len(active) != len(receipt["materials"])):
            raise ValueError("Amended receipt does not preserve unmodified evidence")
    if receipt.get("revises_attempt"):
        previous = (directory.parent / receipt["revises_attempt"]).resolve()
        if (receipt.get("parent_attempt") or previous.parent != directory.parent or previous.name >= directory.name
                or file_hash(previous / "material_receipt.json") != receipt["revises_receipt_sha256"]
                or file_hash(previous / "analysis_matrix.json") != receipt["revision_source_matrix_sha256"]
                or theory_content(load(previous / "framework.json")) == theory_content(framework)):
            raise ValueError("Theory revision does not bind its source collection and matrix")
        binding(work, previous)
        if state.get("literature_tracks") and review_record["invocation_id"] == load(
                previous / "theory_review/provider_receipt.json")["invocation_id"]:
            raise ValueError("A revised theory needs a new independent review invocation")
    question_contract = frozen.get("question_contract")
    if question_contract and (question_contract != state.get("question_contract")
            or framework["core_question"] != question_contract["core_question"]):
        raise ValueError("The framework must preserve the registered core academic question")
    empirical_question = question_contract["empirical_question"] if question_contract else frozen["question"]
    if receipt.get("reused_preliminary"):
        from qual_materials import verify_reused_preliminary
        verify_reused_preliminary(work, directory)
    method = frozen["research_method"]
    reviewed = state["history"][-1]
    from staged_topic import evidence_hash
    if (state["status"] != "frozen" or state["question"] != frozen["question"]
            or reviewed["outcome"] != "pass" or reviewed["question"] != frozen["question"]
            or reviewed["evidence_sha256"] != frozen["evidence_sha256"]
            or frozen["evidence_sha256"] != evidence_hash(
                work, state, work / "merged_literature.json", work / "initial/theories.json")
            or evidence_digest(reviewed) != frozen["review_sha256"]
            or conversion["new_question"] != empirical_question
            or conversion["core_question"] != framework["core_question"]
            or receipt["run_id"] != work.name or receipt["phase"] != "framework_collection"
            or receipt["conversion_sha256"] != evidence_digest(conversion)
            or receipt["framework_sha256"] != evidence_digest(framework)
            or receipt["events_sha256"] != file_hash(directory / (
                "external_materials.json" if receipt.get("engine") == "external_snapshot_v1" else "events.jsonl"))
            or receipt["response_sha256"] != file_hash(directory / "response.json")):
        raise ValueError("Question, reviewed freeze or qualitative evidence changed")
    return {
        "question_id": "RQ-" + digest([work.name, "S08"])[:24],
        "semantic_version": digest([framework["core_question"], frozen["question"], method,
                                    frozen["design"], frozen["review_sha256"]]),
        "core_question": framework["core_question"], "specific_question": empirical_question,
        "method": method["path"], "freeze_sha256": file_hash(work / "s08_topic.json"),
        "framework_sha256": file_hash(directory / "framework.json"),
        "receipt_sha256": file_hash(directory / "material_receipt.json"),
    }
