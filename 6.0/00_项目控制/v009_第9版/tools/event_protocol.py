"""Preserve critical exchanges and case-level evidence for experimental research."""

import argparse
from pathlib import Path
import sys
from urllib.parse import urlsplit

PUBLIC_EVENT_SOURCES = (
    "网络定性优先按题目在小红书、豆瓣、知乎、百度贴吧、小黑盒、微博等公开平台查找当事人亲历与发言，"
    "也可使用与场域相符的公开平台。记录实际查询、来源链接、原文位置和访问失败。"
    "区分当事人自述、转述、核实事实与推断，合并同一事件的转载。"
    "官方政策及裁决主要辅助核证规则、时间与事件；研究制度文本本身时可作为直接证据。"
    "缺少可核验亲历材料时记录缺口。"
)

EVERYDAY_ACCOUNTS = (
    "默认检索平台为豆瓣、微博、知乎、贴吧、小黑盒，平台之间没有固定优先级。"
    "平台不可访问时记录原因并切换其他平台，只使用公开可访问内容，不登录或绕过限制。"
    "优先找普通人亲述的具体生活经历，包括行动、人际互动、关系变化、选择、困惑及结果。"
    "优先保留交代具体情境、行动经过和实际结果的原帖与相关评论互动，区分原帖、评论者自述和转述。"
    "抽象观点、新闻转载和一般热点评论不算亲历。新闻、政策及统计主要用于补充和事实核验。"
    "记录原文定位、访问结果与证据边界，避免收录可识别个人的信息。"
)

FIRSTHAND_OBSERVATION = EVERYDAY_ACCOUNTS + (
    "用原生网页搜索广泛浏览日常生活。观察不限定领域，不要求当事人讨论社会学，"
    "也不按既有学术概念、宏观问题或热点筛选。"
    "比较多个独立事件的共同条件、行为差异、反常或矛盾，先写经验疑问，再做概念化和理论深化。"
)


def traceable_source(url):
    parsed = urlsplit(url)
    return ((parsed.scheme == "https" and parsed.hostname)
            or (parsed.scheme == "field-source" and parsed.netloc == "local"
                and bool(parsed.path.strip("/"))))


def firsthand_events(reality, comparison, source_urls):
    """Link independently described events to the original firsthand accounts."""
    sources = set()
    for source in reality["sources"]:
        url = source["url"]
        if (source["kind"] == "firsthand_account" and traceable_source(url)
                and all(isinstance(source.get(key), str) and source[key].strip()
                        for key in ("locator", "context", "action", "result"))):
            sources.add(url)

    events = {}
    for event in comparison["events"]:
        facts = event["retained_facts"] + event["uncertain_facts"]
        urls = {source_urls[fact["source_id"]] for fact in facts
                if fact["status"] in {"single_account", "corroborated"}}
        if urls & sources:
            events[event["identity"]] = urls & sources
    if not events:
        raise ValueError("Record a traceable public firsthand observation")
    return events


OBSERVATION = (
    "优先找真实事件和行动过程。观察事件、互动、决策和认知；这些是观察角度，不是论文章节。"
    "比较现实与有依据的预期，保留证据边界；允许具有独立价值的正常现象。"
    "解释时按问题自由选择行动、结构或结构—行动视角。可关注认知、协商与选择，"
    "制度、资源和权力约束，或条件与行动的相互作用。说明会改变结果的机制与竞争解释；"
    "制度条文和操作步骤可以作材料，但单凭它们不足以解释社会结果。"
)


def validate_exchange(packet):
    for key in ("expectation", "observation", "initial_explanation", "challenge",
                "candidate_question"):
        if not isinstance(packet.get(key), str) or not packet[key].strip():
            raise ValueError("Record the observation, expectation, explanation, challenge and resulting question")
    if packet.get("research_actor") == packet.get("critical_actor") or not all(
            packet.get(key) for key in ("research_actor", "critical_actor", "critical_receipt")):
        raise ValueError("Bind the independent critical contribution before searching literature")


def compare_events(packet):
    """Audit evidence attribution; academic interpretation is supplied by researchers."""
    sources = packet["sources"]
    seen = set()
    events = []
    for event in packet["events"]:
        identity = event["identity"].strip()
        if not identity or identity in seen:
            raise ValueError("Merge repeat accounts of the same event before comparison")
        seen.add(identity)
        retained, uncertain = [], []
        for fact in event["facts"]:
            if not fact.get("statement") or not fact.get("use") or type(fact.get("key")) is not bool:
                raise ValueError("Explain what the source says and what it can support")
            if fact["source_id"] not in sources or not traceable_source(sources[fact["source_id"]]):
                raise ValueError("Use a traceable source")
            if fact["status"] not in {"corroborated", "single_account", "unverified", "contradicted", "inference"}:
                raise ValueError("Classify credibility at fact level")
            if fact["status"] == "corroborated":
                retained.append(fact)
            else:
                uncertain.append(fact)
        events.append({"identity": identity, "retained_facts": retained, "uncertain_facts": uncertain,
                       "critical_gaps": [row["statement"] for row in uncertain if row["key"]]})
    return {"events": events, "event_count": len(events), "sensitivity": packet["sensitivity"],
            "interpretation_status": "pending_independent_review"}


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v007_第7版/tools"))
    from run_mode import research_run
    from staged_topic import digest, load, write

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev-run", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    work = args.dev_run.resolve()
    manifest = research_run(work)
    packet = load(args.input)
    state = load(work / "staged_topic.json")
    exchange_sha = state.get("exchange_sha256")
    if exchange_sha and digest(load(work / "explanation_exchange.json")) != exchange_sha:
        raise ValueError("Event comparison requires unchanged explanation and challenge")
    if not exchange_sha and state["status"] != "explanation_exchange":
        raise ValueError("Record the reality context before comparing events")
    result = compare_events(packet)
    result.update(run_id=manifest["run_id"], input_sha256=digest(packet),
                  exchange_sha256=exchange_sha, reality_sha256=state.get("reality_sha256"),
                  formal_eligible=False)
    output = work / "event_comparison.json"
    if output.exists():
        raise FileExistsError("Preserve the prior event comparison")
    write(output, result)
    print(output)


if __name__ == "__main__":
    main()
