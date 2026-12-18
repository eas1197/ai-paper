"""Track a theoretical framework and the evidence used to test it."""

from collect_common import digest, sha

FRAMEWORK_CONTEXT = ("core_question", "core_concept", "meaning", "choice", "nearest_study",
                     "existing_explanation", "limitation", "proposed_increment", "integration")
DIMENSION_FIELDS = ("id", "name", "deduction", "proposition", "needed_material", "relationship")
CLAIM_FIELDS = ("conclusion", "boundary", "unresolved", "alternatives")
RELATIONS = {"support", "counterexample", "competing", "context"}


def require_text(row, keys):
    if any(not isinstance(row.get(key), str) or not row[key].strip() for key in keys):
        raise ValueError("Document the required research reasoning")


def validate_framework(framework):
    require_text(framework, FRAMEWORK_CONTEXT)
    dimensions = framework.get("dimensions")
    if not isinstance(dimensions, list) or not dimensions:
        raise ValueError("Supply the dimensions derived from the core concept")
    ids = {}
    for dimension in dimensions:
        require_text(dimension, DIMENSION_FIELDS)
        identifier = dimension["id"]
        if identifier in ids:
            raise ValueError("Duplicate framework dimension")
        ids[identifier] = dimension
    return ids


def validate_theory_basis(framework, literature, theories, *, work):
    """Check the evidence contract before directed collection."""
    validate_framework(framework)
    readings = framework.get("core_readings")
    if not isinstance(readings, dict) or not readings:
        raise ValueError("Document core readings before directed collection")
    known = {row["article_id"] for row in literature["rows"]}
    for key, note in readings.items():
        if key not in known:
            raise ValueError("Core reading must identify a verified article")
        require_text(note, ("question", "explanation", "finding", "conditions", "boundary",
                            "theoretical_relationship", "use"))
        claims = note.get("claims")
        if not isinstance(claims, list) or not claims or any(not isinstance(claim, dict) for claim in claims):
            raise ValueError("A core reading must include evidence-backed claims")
        for claim in claims:
            require_text(claim, ("claim", "locator"))
            if claim.get("kind") not in {"source", "empirical_finding", "synthesis", "inference"}:
                raise ValueError("Distinguish source claims, synthesis and inference")
            if claim.get("requires_fulltext") and claim.get("reading") != "relevant_body":
                raise ValueError("A fulltext-dependent claim remains pending")
            if claim.get("reading") == "relevant_body":
                evidence = claim.get("body_evidence")
                if not isinstance(evidence, dict) or evidence.get("article_id") != key:
                    raise ValueError("Relevant body reading requires an article-bound evidence receipt")
                require_text(evidence, ("snapshot", "sha256", "excerpt", "locator", "source_url"))
                snapshot = (work / evidence["snapshot"]).resolve()
                if (not snapshot.is_relative_to(work.resolve()) or not snapshot.is_file()
                        or evidence["locator"] != claim["locator"] or not evidence["source_url"].startswith("https://")
                        or sha(snapshot) != evidence["sha256"]
                        or evidence["excerpt"] not in snapshot.read_text(encoding="utf-8-sig")):
                    raise ValueError("Relevant body snapshot or locator does not match the reading receipt")
    from writing_plan import progressive_review
    progressive_review(dict(framework, plan_contract="progressive_v2"),
                       {key: {"kind": "literature"} for key in readings})
    known = set(readings) | {row.get("theory_id") or row.get("id") or ('T_' + digest(row)[:20])
                             for row in theories}
    for dimension in framework["dimensions"]:
        require_text(dimension, ("conditions", "intermediate_reasoning", "observable", "counterevidence"))
        sources = set(dimension["theory_source_ids"])
        if not sources or not sources <= known or any(key in dimension for key in ("finding", "conclusion", "result")):
            raise ValueError("Anticipate observations from theory and leave findings to the matrix")


def analysis_matrix(framework, receipt, findings):
    dimensions = validate_framework(framework)
    if (receipt.get("phase") != "framework_collection"
            or receipt.get("framework_sha256") != digest(framework)
            or receipt.get("status") != "pending_independent_review"):
        raise ValueError("Use the collection bound to this version of the framework")
    materials = {row["material_id"]: row for row in receipt["materials"]}
    rows = {}
    for finding in findings:
        key = finding["dimension_id"]
        if key not in dimensions or key in rows:
            raise ValueError("Each matrix row must refer to one distinct dimension")
        require_text(finding, CLAIM_FIELDS)
        bound = []
        seen = set()
        references = finding.get("evidence")
        if not isinstance(references, list):
            raise ValueError("Record the evidence list, including an empty list where unresolved")
        for item in references:
            identifier = item["material_id"]
            if identifier not in materials or identifier in seen or item["relation"] not in RELATIONS:
                raise ValueError("Use a traceable evidence ID and describe its relation to the claim")
            require_text(item, ("reason",))
            seen.add(identifier)
            material = materials[identifier]
            bound.append({**item, "url": material["url"], "locator": material["locator"],
                          "kind": material["kind"]})
        if not bound and finding.get("status") != "unresolved":
            raise ValueError("A dimension without usable evidence remains unresolved")
        if finding.get("status") not in {"tentative", "unresolved"}:
            raise ValueError("Separate exploratory interpretation from unresolved claims")
        rows[key] = {**dimensions[key], **{field: finding[field] for field in CLAIM_FIELDS},
                     "dimension_id": key, "status": finding["status"], "evidence": bound}
    if set(rows) != set(dimensions):
        raise ValueError("Include every dimension, including those still unresolved")
    return {"status": "pending_independent_review", "framework_sha256": digest(framework),
            "collection_sha256": digest(receipt), "theoretical_increment_status": "proposed",
            "rows": [rows[key] for key in dimensions]}

def writing_findings(matrix):
    """Group repeated findings while preserving each evidence assignment."""
    findings = {}
    for row in matrix["rows"]:
        tentative = row["status"] == "tentative"
        evidence = [
            {key: item[key] for key in ("material_id", "relation", "locator")}
            for item in row["evidence"]
            if tentative or item["relation"] in {"counterexample", "competing"}
        ]
        if not tentative and not evidence:
            continue
        explanation = row["conclusion"] if tentative else None
        key = explanation if explanation else row["dimension_id"]
        finding = findings.setdefault(key, {"explanation": explanation, "bindings": []})
        finding["bindings"].append({
            "dimension_id": row["dimension_id"],
            "conditions": row["boundary"],
            "contrast": row["alternatives"],
            "evidence": evidence,
        })
    return list(findings.values())
