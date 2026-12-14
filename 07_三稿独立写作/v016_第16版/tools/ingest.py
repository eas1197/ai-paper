"""Ingest a frozen upstream topic/run into a clean writing_b workspace.

Strictly read-only on upstream runs. Separates backend provenance ledgers from
the clean author-facing brief, stripping audit/verification fields such as
unresolved/observable/counterevidence/limits.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MODULE_DIR = Path(__file__).resolve().parents[1]
SPEC_FILE = ROOT / "语言库与结构库要求.md"
STRUCTURE_LIB = MODULE_DIR / "libraries/structure_library.json"
LANGUAGE_LIB = MODULE_DIR / "libraries/language_library.json"
V009_DIR = ROOT / "00_项目控制" / "v009_第9版"


def resolve_topic_run(run_id_or_path: str | Path, *, mode: str = "formal") -> Path:
    """Resolve an upstream frozen topic run from either a directory path or a v009 run_id."""
    raw = Path(run_id_or_path)
    if raw.is_dir() and (raw / "s08_topic.json").is_file():
        return raw.resolve()
    candidates = []
    if mode == "dev":
        candidates.extend([V009_DIR / "runs_dev" / str(run_id_or_path), V009_DIR / "runs_candidate" / str(run_id_or_path)])
    else:
        candidates.extend([V009_DIR / "runs_candidate" / str(run_id_or_path), V009_DIR / "runs_dev" / str(run_id_or_path)])
    for cand in candidates:
        if cand.is_dir() and (cand / "s08_topic.json").is_file():
            return cand.resolve()
    if raw.is_dir():
        raise FileNotFoundError(f"Directory exists but is missing frozen s08_topic.json: {raw.resolve()}")
    searched = ", ".join(str(c) for c in candidates)
    raise FileNotFoundError(f"Could not locate frozen topic run '{run_id_or_path}' (searched: {searched})")


def default_work_dir(source_dir: str | Path) -> Path:
    """Return an isolated writing workspace outside the read-only upstream topic run."""
    run_id = Path(source_dir).resolve().name
    return (ROOT / "runs" / "writing_v016" / run_id).resolve()

AUDIT_STRIP_KEYS = {
    "unresolved",
    "observable",
    "counterevidence",
    "evidence_boundary",
    "limits",
    "needed_material",
    "missing_evidence",
    "verification_threshold",
}


DEFAULT_WORDS = 18000
FORMAL_RANGE = (16000, 20000)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_value(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _citation_marker(authors: list[str], year: str | int | None) -> str:
    y = str(year or "").strip()
    clean = [str(a).strip() for a in (authors or []) if str(a).strip()]
    if not clean:
        return f"匿名，{y}" if y else "匿名"
    is_en = all(re.fullmatch(r"[A-Za-z.\-\s']+", name) for name in clean)
    if is_en:
        surnames = [name.split()[-1] if "," not in name else name.split(",")[0].strip() for name in clean]
        if len(surnames) == 1:
            author_part = surnames[0]
        elif len(surnames) == 2:
            author_part = f"{surnames[0]} & {surnames[1]}"
        else:
            author_part = f"{surnames[0]} et al."
        return f"{author_part}, {y}" if y else author_part
    if len(clean) == 1:
        author_part = clean[0]
    elif len(clean) == 2:
        author_part = f"{clean[0]}、{clean[1]}"
    else:
        author_part = f"{clean[0]}等"
    return f"{author_part}，{y}" if y else author_part


def _load_qualitative_theories(attempt_dir: Path) -> list[dict]:
    fw_path = attempt_dir / "framework.json"
    if not fw_path.is_file():
        return []
    fw = load_json(fw_path)
    theories = []
    seen = set()
    candidates = []
    for key in ("theories", "classic_theories", "core_theories", "theory_sources"):
        val = fw.get(key)
        if isinstance(val, list):
            candidates.extend(val)
        elif isinstance(val, dict):
            candidates.extend(val.get("rows", []))
    for row in candidates:
        if not isinstance(row, dict):
            continue
        tid = row.get("theory_id") or row.get("id") or f"T_{sha256_value(row)[:12]}"
        if tid in seen:
            continue
        seen.add(tid)
        theories.append({
            "source_id": tid,
            "kind": "theory",
            "title": row.get("title") or row.get("name") or row.get("work") or "",
            "authors": row.get("authors") or ([row["author"]] if row.get("author") else []),
            "year": str(row.get("year") or ""),
            "summary": row.get("summary") or row.get("core_argument") or row.get("proposition") or "",
            "citation": row.get("citation") or row.get("entry") or "",
            "marker": row.get("marker") or _citation_marker(
                row.get("authors") or ([row["author"]] if row.get("author") else []),
                row.get("year"),
            ),
        })
    return theories


def _collect_raw_texts(attempt_dir: Path) -> list[dict]:
    texts = []
    for path in sorted(attempt_dir.glob("*.txt")):
        content = path.read_text(encoding="utf-8-sig", errors="replace").strip()
        if not content:
            continue
        texts.append({
            "file": path.name,
            "path": str(path),
            "sha256": sha256_file(path),
            "chars": len(content),
            "excerpt": content[:4000],
            "full_text": content,
        })
    return texts


def ingest_candidate_run(source_dir: str | Path, work_dir: str | Path, *, analysis_attempt: str = "attempt_001") -> dict:
    """Ingest a v009 runs_candidate/<run_id> directory into writing_b workspace."""
    src = Path(source_dir).resolve()
    dst = Path(work_dir).resolve()
    dst.mkdir(parents=True, exist_ok=True)

    s08_path = src / "s08_topic.json"
    if not s08_path.is_file():
        raise FileNotFoundError(f"Missing s08_topic.json in {src}")
    s08 = load_json(s08_path)
    method_path = s08.get("research_method", {}).get("path", "online_qualitative")
    route = "quantitative" if method_path == "quantitative" else "qualitative"

    input_locks = [{"path": str(s08_path), "sha256": sha256_file(s08_path)}]

    # Literature
    lit_path = src / "merged_literature.json"
    literature_clean = []
    literature_ledger = []
    if lit_path.is_file():
        input_locks.append({"path": str(lit_path), "sha256": sha256_file(lit_path)})
        lit_data = load_json(lit_path)
        for row in lit_data.get("rows", []):
            aid = row.get("article_id") or f"L_{sha256_value(row)[:16]}"
            authors = row.get("authors") or []
            year = str(row.get("year") or "")
            marker = _citation_marker(authors, year)
            literature_clean.append({
                "source_id": aid,
                "marker": marker,
                "authors": authors,
                "year": year,
                "title": row.get("title") or "",
                "journal": row.get("journal") or "",
                "volume": row.get("volume") or "",
                "issue": row.get("issue") or "",
                "pages": row.get("pages") or "",
                "summary": row.get("abstract_summary") or row.get("abstract_excerpt") or "",
                "relevance": row.get("relevance") or "",
            })
            if route == "qualitative":
                # Preserve supplied evidence, without projecting our relevance notes onto the source.
                for key in ("reading_mode", "abstract_excerpt", "abstract_locator"):
                    if row.get(key) and row[key] != literature_clean[-1]["summary"]:
                        literature_clean[-1][key] = row[key]
            literature_ledger.append({
                "source_id": aid,
                "kind": "literature",
                "marker": marker,
                "authors": authors,
                "year": year,
                "title": row.get("title") or "",
                "journal": row.get("journal") or "",
                "volume": row.get("volume") or "",
                "issue": row.get("issue") or "",
                "pages": row.get("pages") or "",
                "doi": row.get("doi"),
                "url": row.get("url") or row.get("abstract_url") or "",
            })

    # Qualitative empirical materials (audit fields stripped from clean_brief)
    materials_clean = []
    materials_ledger = []
    raw_texts = []
    theories = []
    attempt_dir = src / "qualitative_framework" / analysis_attempt
    if attempt_dir.is_dir():
        receipt_path = attempt_dir / "material_receipt.json"
        if receipt_path.is_file():
            input_locks.append({"path": str(receipt_path), "sha256": sha256_file(receipt_path)})
            receipt = load_json(receipt_path)
            rows = receipt.get("materials") or receipt.get("rows") or []
            for idx, row in enumerate(rows, 1):
                mid = row.get("material_id") or f"MAT_{idx:03d}"
                clean_row = {
                    "case_index": idx,
                    "subject": row.get("subject") or "",
                    "date": row.get("date") or "",
                    "context": row.get("context") or "",
                    "key_facts": row.get("relation") or row.get("summary") or "",
                    "source_note": row.get("locator") or "",
                }
                materials_clean.append(clean_row)
                materials_ledger.append({
                    "source_id": mid,
                    "kind": "empirical",
                    "case_index": idx,
                    "subject": row.get("subject") or "",
                    "date": row.get("date") or "",
                    "locator": row.get("locator") or "",
                    "url": row.get("url") or "",
                    "backend_limits": row.get("limits") or "",
                })
        raw_texts = _collect_raw_texts(attempt_dir)
        for item in raw_texts:
            input_locks.append({"path": item["path"], "sha256": item["sha256"]})
        theories = _load_qualitative_theories(attempt_dir)
        if (attempt_dir / "framework.json").is_file():
            input_locks.append({
                "path": str(attempt_dir / "framework.json"),
                "sha256": sha256_file(attempt_dir / "framework.json"),
            })

    # Quantitative fallback: copy clean research question, hypotheses and results summary if present
    quant_results = None
    if route == "quantitative":
        for fname in ("results_summary.json", "analysis_results.json"):
            cand = src / fname
            if cand.is_file():
                input_locks.append({"path": str(cand), "sha256": sha256_file(cand)})
                quant_results = load_json(cand)
                break

    research_case = s08.get("research_case", {})
    clean_brief = {
        "schema_version": "writing_b_brief_v1",
        "run_id": src.name,
        "route": route,
        "research_question": s08.get("question") or research_case.get("core_question") or "",
        "context": research_case.get("context") or "",
        "design_summary": s08.get("design") or "",
        "propositions_or_hypotheses": research_case.get("hypotheses_or_propositions") or [],
        "theories": theories,
        "literature": literature_clean,
        "empirical_materials": materials_clean,
        "raw_case_texts": [
            {"file": item["file"], "chars": item["chars"], "text": item["full_text"]}
            for item in raw_texts
        ],
        **({"quantitative_results": quant_results} if quant_results is not None else {}),
    }

    source_ledger = {
        "schema_version": "writing_b_ledger_v1",
        "run_id": src.name,
        "source_dir": str(src),
        "literature": literature_ledger,
        "theories": theories,
        "materials": materials_ledger,
        "raw_text_files": [{"file": item["file"], "path": item["path"], "sha256": item["sha256"]} for item in raw_texts],
    }

    brief_path = write_json(dst / "clean_brief.json", clean_brief)
    ledger_path = write_json(dst / "source_ledger.json", source_ledger)

    for lib_path in (STRUCTURE_LIB, LANGUAGE_LIB):
        if lib_path.is_file():
            input_locks.append({"path": str(lib_path), "sha256": sha256_file(lib_path)})
    if SPEC_FILE.is_file():
        input_locks.append({"path": str(SPEC_FILE), "sha256": sha256_file(SPEC_FILE)})

    manifest = {
        "pipeline": "writing_b",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_id": src.name,
        "route": route,
        "source_dir": str(src),
        "work_dir": str(dst),
        "brief_sha256": sha256_file(brief_path),
        "ledger_sha256": sha256_file(ledger_path),
        "input_locks": input_locks,
        "counts": {
            "literature": len(literature_clean),
            "theories": len(theories),
            "empirical_materials": len(materials_clean),
            "raw_case_texts": len(raw_texts),
        },
        "stripped_audit_fields": sorted(AUDIT_STRIP_KEYS),
    }
    write_json(dst / "manifest.json", manifest)
    return manifest
