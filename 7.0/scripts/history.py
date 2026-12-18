"""Restore archived metadata into a disposable engine for legacy tests."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

ARCHIVES = {
    "01_投稿期刊库/v002_第2版": "3572453^",
    "06_数据方法与分析/v003_第3版": "a178cef^",
}
CONTROL = "00_项目控制"
PRIVATE_LOCKS = {
    f"12_参考项目与迁移/v001_第1版/{name}"
    for name in ("本地资产清单.json", "sources/source_registry.json",
                 "sources/会议纪要_提取文本.md", "sources/会议纪要_第4页核对.png")
}
LOCAL_FIXTURES = {
    "10_共享证据与契约/v001_第1版/evidence_store/README.md": "evidence-store-readme.txt",
    "12_参考项目与迁移/v001_第1版/sources/README.md": "sources-readme.txt",
}



def git(root, *args):
    return subprocess.check_output(["git", "-c", f"safe.directory={root.as_posix()}",
                                    "-C", str(root), *args], stderr=subprocess.PIPE)


def put(engine, relative, raw):
    path = engine / relative
    if not path.resolve().is_relative_to(engine.resolve()):
        raise ValueError(relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def restore(root, engine):
    """Use local Git only. Keep restored files outside the production engine."""
    root, engine = Path(root).resolve(), Path(engine).resolve()
    if engine.is_relative_to(root / "core"):
        raise ValueError("History fixtures require a disposable engine")
    locks = {}
    for path in sorted((engine / CONTROL).glob("v00[2-5]_*/第1版原件哈希.json")):
        locks.update(json.loads(path.read_text(encoding="utf-8-sig")))
    archive_value = os.environ.get("PAPER_TEST_ARCHIVE")
    archive = Path(archive_value).resolve() if archive_value else None
    unavailable = []
    for relative, sha in locks.items():
        relative = relative.replace("\\", "/")
        target = engine / relative
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == sha:
            continue
        if relative in PRIVATE_LOCKS:
            source = (archive / relative).resolve() if archive else None
            if source is not None and source.is_relative_to(archive) and source.is_file():
                raw = source.read_bytes()
                if hashlib.sha256(raw).hexdigest() == sha:
                    put(engine, relative, raw)
                    continue
            unavailable.append(relative)
            continue
        if "/runs/" in relative:
            unavailable.append(relative)
            continue
        try:
            if relative in LOCAL_FIXTURES:
                raw = (root / "tests/history" / LOCAL_FIXTURES[relative]).read_bytes()
            else:
                raw = git(root, "show", f"901ea4b:{relative}")
        except subprocess.CalledProcessError:
            unavailable.append(relative)
            continue
        for candidate in (raw, raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")):
            if hashlib.sha256(candidate).hexdigest() == sha:
                put(engine, relative, candidate)
                break
        else:
            unavailable.append(relative)
    registries = (engine / CONTROL).glob("v00[2-5]_*/module_registry.json")
    for registry in sorted(registries):
        modules = json.loads(registry.read_text(encoding="utf-8-sig"))["modules"]
        for module in modules:
            directory = module["path"]
            revisions = tuple(dict.fromkeys((ARCHIVES.get(directory, "a178cef^"), "3572453^", "901ea4b")))
            for name in ("CHANGELOG.md", "manifest.json", "模块说明.md", module.get("entrypoint")):
                if not name:
                    continue
                relative = f"{directory}/{name}"
                if (engine / relative).is_file():
                    continue
                for revision in revisions:
                    try:
                        raw = git(root, "show", f"{revision}:{relative}")
                    except subprocess.CalledProcessError:
                        continue
                    put(engine, relative, raw)
                    break
                else:
                    unavailable.append(relative)
            manifest = engine / directory / "manifest.json"
            if manifest.is_file():
                for folder in json.loads(manifest.read_text(encoding="utf-8-sig"))["folders"]:
                    (engine / directory / folder).mkdir(parents=True, exist_ok=True)
    fixture(engine)
    return unavailable


def fixture(engine):
    """Synthetic review contract for V006. No real experience or model call."""
    base = f"{CONTROL}/v006_第6版/outputs"
    excerpt = "TEST synthetic contract anchor"
    raw = excerpt.encode()
    path = f"{base}/TEST_contract.txt"
    put(engine, path, raw)
    question = dict(opportunity_id="O1", text="TEST question?", population="TEST population",
                    scope="TEST scope", comparison="TEST comparison", answer_value="TEST value",
                    concepts=["TEST"])
    bundle = dict(
        schema_version=1,
        evidence=[dict(evidence_id="E1", source_id="TEST", document_id="TEST", excerpt=excerpt,
                       kind="context", locator={"section": "TEST"}, path=path,
                       sha256=hashlib.sha256(raw).hexdigest())],
        opportunities=[dict(opportunity_id="O1", observation="TEST observation",
                            social_process="TEST process", evidence_ids=["E1"])],
        questions=[dict(question, question_id="Q0"), dict(question, question_id="Q1")],
        explanations=[dict(explanation_id="X1", question_id="Q0", author_claim="TEST",
                           applicable_scope="TEST", evidence_strength="TEST", proposed_mechanism=None,
                           observed_result=None, system_inference=None, unknown_reason="Synthetic fixture",
                           evidence_ids=["E1"])],
        critiques=[dict(critique_id="C1", text="TEST", kind="evidence",
                        explanation_ids=["X1"], evidence_ids=["E1"])],
        evolution=[dict(question_id="Q0", next_question_id="Q1", explanation_ids=["X1"],
                        critique_ids=["C1"], disposition="retained", increment="TEST")],
    )
    review = dict(stage="deepening", verdict="DEEPEN", selected_ids=["Q1"],
                  evidence=[dict(evidence_id="E1", locator="TEST", finding="TEST")],
                  strongest_objection="TEST", actual_increment="TEST", gap="TEST", reason="TEST",
                  cost=dict(model_calls=1, search_calls=1), action_worth_cost=True,
                  next_action="TEST", expected_gain="TEST", synthetic=True)
    for name, body in (("D01_问题演化.json", bundle), ("D02_Sol原始返回.json", review)):
        if (engine / f"{base}/{name}").exists():
            raise ValueError(f"Unexpected existing research artifact: {name}")
        put(engine, f"{base}/{name}", json.dumps(body, ensure_ascii=False).encode("utf8"))
    (engine / ".codex-task-temp").mkdir(exist_ok=True)
