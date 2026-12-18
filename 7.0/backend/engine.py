"""CLI adapter for isolated research workspaces."""
from __future__ import annotations

import json
from pathlib import Path
import re
import runpy
import shutil
import sys
import tempfile
from functools import lru_cache

TEMPLATE = Path(__file__).resolve().parents[1] / "core" / "engine"
CONTROL = Path("00_项目控制") / "v009_第9版"
RUN = "study"
METER = Path("11_文献采集适配") / "v007_第7版" / "tools" / "call_usage.py"
_PENDING = "not_started"
WRITING = Path("07_三稿独立写作") / "v016_第16版" / "tools"


@lru_cache(maxsize=1)
def _target_words() -> int:
    return runpy.run_path(str(TEMPLATE / WRITING / "ingest.py"))["DEFAULT_WORDS"]


def defaults() -> dict:
    return {
        "execution_mode": "external", "workflow": "funnel", "discipline": "社会学", "case_source": "web", "theme": "",
        # The funnel's own CLI defaults to web and 社会学. The selected topic
        # always enters the formal B/light handoff. A null voice setting
        # delegates to V16's mode- and manifest-aware default.
        "mode": "formal", "target_words": _target_words(), "materials": [],
        "research_route": "B", "voice_edit": None, "budget_input_tokens": None,
    }


def prepare(project: Path) -> Path:
    """Publish a private copy only after all engine files have been copied."""
    target = project / "engine"
    if (target / "socioweave.py").is_file():
        return target
    if not (TEMPLATE / "socioweave.py").is_file():
        raise FileNotFoundError(f"Research engine template missing: {TEMPLATE}")
    with tempfile.TemporaryDirectory(prefix=".engine-", dir=project) as staging:
        copy = Path(staging) / "engine"
        shutil.copytree(TEMPLATE, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "runs", "runs_funnel", "runs_candidate"))
        try:
            copy.rename(target)
        except OSError:
            if not (target / "socioweave.py").is_file():
                raise
    return target


def _json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _paths(project: Path):
    control = project / "engine" / CONTROL
    funnel = control / "runs_funnel" / RUN
    handoff = _json(funnel / "research_handoff.json")
    winner = handoff.get("winner")
    formal = (
        control / "runs_candidate" / f"{RUN}_{winner}_formal"
        if isinstance(winner, str) and re.fullmatch(r"C[0-9]+", winner)
        else None
    )
    return funnel, formal, project / "writing"


def _input(project: Path, relative: str) -> Path:
    root = (project / "materials").resolve()
    path = (project / relative).resolve()
    if not path.is_relative_to(root) or not path.exists():
        raise ValueError("Input must exist inside the project's materials directory")
    return path


def commands(project: Path, config: dict) -> dict[str, list[str]]:
    """Return available allowlisted commands. Merely listing them performs no work."""
    project = project.resolve()
    funnel, formal, writing = _paths(project)
    cli = [sys.executable, str(project / "engine" / "socioweave.py")]
    cfg = defaults() | config
    output = {}

    if cfg["workflow"] == "quant":
        tool = project / "engine/06_数据方法与分析/v004_第4版/tools/stage06.py"
        out = project / "engine/quant"
        materials = project / "materials"
        files = sorted(f for f in materials.rglob("*") if f.is_file() and f.suffix.lower() in {".csv",".dta",".sav",".zsav"})
        if files:
            if not (out/"datasets.json").exists():
                output["discover"] = [sys.executable,str(tool),"discover","--root",str(materials),"--output",str(out/"datasets.json")]
            for f in files:
                target = out / (f.relative_to(materials).as_posix()+".metadata.json")
                if not target.exists():
                    output["metadata"] = [sys.executable,str(tool),"metadata","--data",str(f),"--output",str(target)]
                    break
        return output

    selection = cli + ["topic", "funnel", RUN]
    if not (funnel / "research_handoff.json").is_file():
        if any((funnel / name).exists() for name in
               ("run_manifest.json", "local_sources.json", "funnel_profile.json", "round_01")):
            output["topic"] = selection
        elif cfg["case_source"] in {"web", "local"}:
            selection += ["--case-source", cfg["case_source"], "--discipline", str(cfg["discipline"])]
            items = []
            if cfg["case_source"] == "local":
                if cfg["theme"]:
                    selection.append("--theme=" + str(cfg["theme"]))
                items = cfg["materials"] or (["materials"] if (project / "materials").is_dir() else [])
                for item in items:
                    selection.extend(["--material", str(_input(project, item))])
            if cfg["case_source"] == "web" or items:
                output["topic"] = selection

    if formal is None:
        return output
    if not (formal / "staged_topic.json").is_file():
        output["handoff"] = cli + ["topic", "handoff", str(funnel)]
        return output

    state = _json(formal / "staged_topic.json").get("status")
    if state in {"initial", "supplemental", "literature_budget_exhausted"}:
        output["advance"] = cli + ["topic", "advance", formal.name, "--mode", "formal"]
    if state in {"preliminary_review","design_review","final_review","materials_pending","S02","S03","S05","S06"}:
        output["prepare"] = cli + ["topic","prepare",formal.name,"--mode","formal"]
    review = config.get("review_report")
    if review and state in {"preliminary_review", "design_review", "final_review", "materials_pending",
                            "S02", "S03", "S05", "S06"}:
        output["review"] = cli + ["topic", "review", formal.name, "--mode", "formal",
                                  "--report", str(_input(project, review))]
    external = config.get("external_batch")
    if external and state in {"initial", "supplemental"}:
        output["external_batch"] = cli + ["topic", state, formal.name, "--mode", "formal",
                                          "--resume", "--external-batch", str(_input(project, external))]
    if state == "s08_ready":
        output["freeze"] = cli + ["topic", "s08", formal.name, "--mode", "formal"]
    if state != "frozen" or not (formal / "s08_topic.json").is_file():
        return output

    work = ["--work-dir", str(writing)]
    write = cli + ["write"]
    if not (writing / "outline_request.json").is_file():
        output["write"] = write + ["start", "--source-dir", str(formal), "--mode",
                                   str(cfg["mode"]), "--target-words", str(cfg["target_words"])] + work
        if isinstance(cfg["voice_edit"], bool):
            output["write"].append("--voice-edit" if cfg["voice_edit"] else "--no-voice-edit")
    elif cfg.get("outline_response"):
        output["save_outline"] = write + ["save-outline", "--outline-json",
                                          str(_input(project, cfg["outline_response"]))] + work

    if _passed(writing, "outline"):
        output["draft_request"] = write + ["draft-request"] + work
        if cfg.get("draft_response") and (writing / "draft_request.json").is_file():
            output["save_draft"] = write + ["save-draft", "--draft-json",
                                            str(_input(project, cfg["draft_response"]))] + work

    if _passed(writing, "draft"):
        voice = _json(writing / "manifest.json").get("voice_edit") is True
        if voice:
            output["voice_prepare"] = write + ["voice-request"] + work
            output["voice_run"] = write + ["voice-run"] + work
            request = _json(writing / "voice_request.json").get("request_id")
            if request and cfg.get("voice_response"):
                output["voice_apply"] = write + ["save-voice", "--request-id", request,
                                                 "--response", str(_input(project, cfg["voice_response"]))] + work
        if not voice or _passed(writing, "voice"):
            output["export"] = write + ["typeset"] + work
    return output


def _passed(writing: Path, phase: str) -> bool:
    report = "typeset_report.json" if phase == "export" else f"{phase}_check.json"
    return _json(writing / report).get("status") == "passed"


def inspect_project(project: Path) -> dict:
    project = project.resolve()
    funnel, formal, writing = _paths(project)
    topic = _json(funnel / "status.json").get("status", _PENDING)
    if (funnel / "research_handoff.json").is_file() and topic == _PENDING:
        topic = "handoff_ready"
    literature = _json(formal / "staged_topic.json").get("status", _PENDING) if formal else _PENDING
    analysis = "frozen" if literature == "frozen" else (
        literature if literature in {"design_review", "materials_pending", "s08_ready"} else _PENDING
    )
    writing_status = _json(writing / "draft_check.json").get("status")
    if not writing_status:
        for name in ("draft_request", "outline", "outline_request", "clean_brief"):
            if (writing / f"{name}.json").is_file():
                writing_status = name
                break
    voice = _json(writing / "voice_check.json").get("status", _PENDING)
    if voice == _PENDING and (writing / "voice_request.json").is_file():
        voice = "requested"
    export = _json(writing / "typeset_report.json").get("status", _PENDING)
    raw_phases = dict(topic=topic, literature=literature, analysis=analysis,
                      writing=writing_status or _PENDING, voice=voice, export=export)
    status = next((phase_status for phase_status in reversed(raw_phases.values())
                   if phase_status != _PENDING), _PENDING)

    meter = TEMPLATE / METER
    usage = dict(input_tokens=0, cached_input_tokens=0, output_tokens=0,
                 invocations=0, unknown_invocations=0)
    if not meter.is_file():raise FileNotFoundError("缺少模型用量统计模块")
    if meter.is_file():
        usage = runpy.run_path(str(meter))["totals"](project)
    usage["calls"] = usage["invocations"]

    roots = {"topic": funnel, "literature": formal, "writing": writing,
             "materials": project / "materials"}
    artifacts = {}
    for group, root in roots.items():
        artifacts[group] = sorted(
            path.relative_to(project).as_posix()
            for path in root.rglob("*")
            if path.is_file() and path.resolve().is_relative_to(project)
            and path.suffix.lower() in {".json", ".md", ".docx", ".txt", ".csv", ".pdf"}
            and path.name not in {"invocation_usage.json", "run_manifest.json"}
        ) if root else []

    quant = sorted((project/"engine/quant").rglob("*.json"))
    if quant:
        raw_phases["analysis"] = status = "metadata" if any(f.name.endswith(".metadata.json") for f in quant) else "identity_unverified"
        artifacts["literature"].extend(f.relative_to(project).as_posix() for f in quant)
    return {"status": status, "phases": {name: {"status": value} for name, value in raw_phases.items()},
            "usage": usage, "artifacts": artifacts}
