"""Versioned context projection for new writing calls, with legacy lookup retained."""

from question_binding import evidence_digest


def compact_request(label, request):
    inputs = request["inputs"]
    if not (label.startswith(("plan_", "initial_matrix_review", "rebuilt_matrix_review"))
            and "framework" in inputs and "matrix" in inputs):
        return request
    result = dict(inputs)
    moved = []
    if "plan_input" in result and "plan" in result:
        result.pop("plan")
        moved.append("Use plan_input as the full outline; the rendered copy is redundant.")
    theory_review = result.get("theory_review")
    if theory_review and "request" in theory_review:
        reviewed = theory_review["request"]
        # Preserve the old review object on disk and only omit exact duplicate top-level entries.
        remaining = {key: value for key, value in reviewed.items()
                     if key not in result or result[key] != value}
        if remaining != reviewed:
            result["theory_review"] = dict(theory_review, request=remaining,
                                           original_request_sha256=evidence_digest(reviewed))
            moved.append("Identical parts of the theory review request are already present at top level.")
    if inputs.get("plan_input"):
        framework = result["framework"]
        packet = inputs["plan_input"]
        duplicate = {key for key in ("core_readings", "review_paths", "review_synthesis")
                     if key in framework and key in packet and framework[key] == packet[key]}
        if duplicate:
            result["framework"] = {key: value for key, value in framework.items() if key not in duplicate}
            moved.append("Read any omitted framework reading notes and review paths from plan_input.")
    if "matrix_review" in label:
        dimensions = {row["id"]: row for row in inputs["framework"].get("dimensions", [])}
        matrix_rows = inputs["matrix"].get("rows", [])
        rows = [{key: value for key, value in row.items()
                 if key not in dimensions.get(row.get("dimension_id"), {})
                 or dimensions[row["dimension_id"]][key] != value}
                for row in matrix_rows]
        if rows != matrix_rows:
            result["matrix"] = dict(inputs["matrix"], rows=rows)
            moved.append("Matrix rows inherit equal dimension fields from framework.dimensions by dimension_id. "
                         "Matrix evidence, conclusions and boundaries remain in the rows.")
    if not moved:
        return request
    result["context_contract"] = "writing_compact_v1"
    return dict(request, inputs=result, instruction=request["instruction"] + " " + " ".join(moved))
