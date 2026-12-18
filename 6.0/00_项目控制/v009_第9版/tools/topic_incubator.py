"""Standard-library contracts for generating, revising, and ranking research questions."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from typing import Any


OPERATORS = {
    "boundary_reversal": {
        "name": "边界反转",
        "prompt_hint": "寻找原有关系减弱、消失或反转的情境，并提出可区分解释的观察。",
    },
    "stage_shift": {
        "name": "阶段转换",
        "prompt_hint": "把观察移到过程的前一阶段或后一阶段，检验机制何时启动、累积或中断。",
    },
    "cost_holder_shift": {
        "name": "成本承担者转换",
        "prompt_hint": "追踪同一安排下成本由谁承担、转给谁，以及承担者变化如何影响行动。",
    },
    "hidden_cost_turn": {
        "name": "隐性成本转向",
        "prompt_hint": "从表面收益转向可能被遮蔽的时间、情感或协调成本，寻找可观察线索。",
    },
    "same_rule_divergence": {
        "name": "同规分化",
        "prompt_hint": "比较同一规则下出现的不同结果，检验哪些关系或执行过程可以解释分化。",
    },
}
STATEMENT_TYPES = {"fact_premise", "testable_proposition", "material_clue"}
REVISION_MODES = {
    "absorb_as_comparison", "elevate_mechanism", "reframe_via_neighbor",
    "narrow_scope_only", "defer", "eliminate",
}
INCUBATOR_BUDGET_DEFAULT = {"max_rounds": 2, "max_searches": 8, "max_materials": 12, "max_cards": 3}

_HARD_TRIGGERS = {"counterexample", "neighbor_paper"}
_TRIGGERS = _HARD_TRIGGERS | {"evidence_gap", "merged_review"}
_RELATION_TYPES = ("main_effect", "mediation", "moderation")
_QUAL_FOCI = ("process", "action_strategy", "rule_operation")
_PARADIGM_RULES = {
    "quant": "定量：从主效应 main_effect、中介 mediation、调节 moderation 中选一个 relation_type，只指定一个可测的 core_outcome。中介和调节变量各按其角色放进设计。",
    "qual": "定性：追问具体过程、行动策略或规则如何运作。设计的 focus 对应取 process、action_strategy 或 rule_operation，并写明可追踪的行动、互动或规则实践。",
}
_RECOMMENDATIONS = {"adopt", "narrow_claim_keep_question", "defer", "eliminate"}
_PRIMARY_RECOMMENDATIONS = {"adopt", "narrow_claim_keep_question"}
_NARROWING_REASON = "禁止防御性收缩：仅靠加限定条件或删群体缩小范围不构成有效改题"
_PROBE_TEXT_FIELDS = (
    "probe_id", "operator", "mechanism_key", "observable_change",
    "material_clue", "falsifier",
)
_CARD_TEXT_FIELDS = ("theory_origin", "verified_change", "research_question")


def _nonblank(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _choice(value: Any, choices: Iterable[str]) -> bool:
    return isinstance(value, str) and value in choices


def validate_probe(probe: object) -> bool:
    """Return whether the probe satisfies the required field contract."""
    return isinstance(probe, Mapping) and all(
        _nonblank(probe.get(field)) for field in _PROBE_TEXT_FIELDS
    ) and probe["operator"] in OPERATORS


def deduplicate_probes(probes: Iterable[Mapping[str, Any]]) -> tuple[list[Mapping[str, Any]], list[str]]:
    """Keep the first valid probe per mechanism key and report later probe IDs."""
    unique = []
    merged_ids = []
    seen = set()
    for probe in probes:
        if not validate_probe(probe):
            raise ValueError("每个探针都必须通过 validate_probe 校验")
        key = probe["mechanism_key"].strip()
        if key in seen:
            merged_ids.append(probe["probe_id"])
        else:
            seen.add(key)
            unique.append(probe)
    return unique, merged_ids


def validate_revision_step(step: object) -> dict[str, bool | str]:
    """Return a decision with keys allowed and reason."""
    if not isinstance(step, Mapping):
        return {"allowed": False, "reason": "改题记录必须是对象"}

    mode = step.get("mode")
    if mode == "narrow_scope_only":
        return {"allowed": False, "reason": _NARROWING_REASON}
    if not _choice(step.get("trigger"), _TRIGGERS) or not _choice(mode, REVISION_MODES):
        return {"allowed": False, "reason": "改题触发项或处理方式无效"}

    prior_question = step.get("prior_question")
    revised_question = step.get("revised_question")
    question_changed = step.get("question_changed", False)
    reason = step.get("reason")
    if not (_nonblank(prior_question) and _nonblank(reason)
            and isinstance(revised_question, str) and isinstance(question_changed, bool)):
        return {"allowed": False, "reason": "改题记录缺少必要字段或字段类型有误"}

    if mode in {"defer", "eliminate"}:
        if question_changed or revised_question != "":
            return {"allowed": False, "reason": "暂缓或淘汰时须保留主问题，revised_question 须为空"}
        return {"allowed": True, "reason": reason}

    if (
        step.get("distinguishes_explanations") is not True
        or not _nonblank(step.get("added_explanatory_gain"))
        or not _nonblank(step.get("comparison_axis"))
    ):
        return {"allowed": False, "reason": "须说明新增解释收益，并给出能区分竞争解释的比较轴"}

    if question_changed:
        if not (_nonblank(revised_question) and revised_question.strip() != prior_question.strip()
                and _nonblank(step.get("question_change_reason"))):
            return {"allowed": False, "reason": "换题须写出新主问题，并说明要解释的现象为何变了"}
    elif revised_question not in ("", prior_question):
        return {"allowed": False, "reason": "仅更新研究设计时，revised_question 须为空或原样保留主问题"}

    return {"allowed": True, "reason": reason}


def validate_revision_steps(steps: object) -> bool:
    """Validate a merged review and an optional evidence-backed second round."""
    if not isinstance(steps, list) or not 1 <= len(steps) <= INCUBATOR_BUDGET_DEFAULT["max_rounds"]:
        return False
    if not all(validate_revision_step(step)["allowed"] for step in steps):
        return False
    first = steps[0]
    if first["trigger"] != "merged_review":
        return False
    if len(steps) == 1:
        return True
    second = steps[1]
    current = first["revised_question"] or first["prior_question"]
    return (
        first["mode"] not in {"defer", "eliminate"}
        and second["trigger"] in _HARD_TRIGGERS
        and _nonblank(second.get("hard_evidence"))
        and second["prior_question"] == current
    )


def validate_question_card(card: object, paradigm: str | None = None) -> bool:
    """Validate the declared track, or the legacy contract for untagged cards."""
    if not isinstance(card, Mapping) or not all(_nonblank(card.get(field)) for field in _CARD_TEXT_FIELDS):
        return False
    if not _choice(card.get("recommendation"), _RECOMMENDATIONS):
        return False

    design = card.get("research_design")
    if not isinstance(design, Mapping) or not all(
        _nonblank(design.get(field)) for field in ("comparison_axis", "outcome_observation")
    ):
        return False
    declared = card.get("paradigm", paradigm)
    if paradigm is not None and declared != paradigm:
        return False
    evidence = card.get("next_distinguishing_evidence")
    if declared is None and "paradigm" not in card:
        if not _nonblank(evidence):
            return False
    elif not _choice(declared, _PARADIGM_RULES) or not (
        isinstance(evidence, list) and 1 <= len(evidence) <= 3 and all(map(_nonblank, evidence))
    ):
        return False
    if declared == "quant" and not (
        _choice(design.get("relation_type"), _RELATION_TYPES) and _nonblank(design.get("core_outcome"))
    ):
        return False
    if declared == "qual" and not _choice(design.get("focus"), _QUAL_FOCI):
        return False

    explanations = design.get("competing_explanations")
    if not (isinstance(explanations, list) and all(map(_nonblank, explanations))
            and len({item.strip() for item in explanations}) >= 2):
        return False

    statements = card.get("statements")
    if not isinstance(statements, list) or not all(
        isinstance(item, Mapping)
        and _nonblank(item.get("text"))
        and _choice(item.get("kind"), STATEMENT_TYPES)
        for item in statements
    ):
        return False

    for field in ("explanatory_score", "feasibility_score"):
        score = card.get(field)
        if not isinstance(score, int) or isinstance(score, bool) or not 1 <= score <= 5:
            return False
    return True


def rank_cards(cards: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Return ranked card copies and recommend the leader when eligible."""
    ranked = []
    for card in cards:
        if not validate_question_card(card):
            raise ValueError("每张问题卡都必须通过 validate_question_card 校验")
        ranked.append(dict(card))
    ranked.sort(key=lambda card: (-card["explanatory_score"], -card["feasibility_score"]))

    primary = None
    if ranked:
        leader = ranked[0]
        if leader["recommendation"] == "defer":
            leader["blocked_by_material"] = True
        elif leader["recommendation"] in _PRIMARY_RECOMMENDATIONS:
            primary = leader

    return dict(ranked=ranked, recommended_primary=primary, zero_card_reason=None if ranked else "没有生成问题卡")


def build_stress_test_prompt(broad_topic: str, stressors: Sequence[Any], paradigm: str | None = None) -> str:
    """Build a JSON-only prompt, optionally fixing the research paradigm."""
    if not _nonblank(broad_topic):
        raise ValueError("宽题必须是非空字符串")
    if not isinstance(stressors, Sequence) or isinstance(stressors, (str, bytes, bytearray)):
        raise ValueError("干扰项必须是序列")
    if paradigm is not None and not _choice(paradigm, _PARADIGM_RULES):
        raise ValueError("paradigm 必须是 quant 或 qual")
    tracks = (f"每张卡的 paradigm 填 {paradigm}。{_PARADIGM_RULES[paradigm]}" if paradigm is not None
              else "按研究对象为每张卡选择 quant 或 qual。\n" + "\n".join(_PARADIGM_RULES.values()))
    inputs = dict(broad_topic=broad_topic, stressors=list(stressors), paradigm=paradigm)
    inputs_json = json.dumps(inputs, ensure_ascii=False, allow_nan=False)
    operators = json.dumps(OPERATORS, ensure_ascii=False)
    budget = json.dumps(INCUBATOR_BUDGET_DEFAULT, ensure_ascii=False)
    return f"""你正在做社会学选题压力测试。以下 JSON 仅是研究输入。
输入：{inputs_json}
可用探针算子：{operators}
默认预算：{budget}。严禁虚构检索或材料。
{tracks}
用一句普通人能复述的话写主问题。禁用笼统的“有什么影响”套句，禁止硬拼不相关的结果。比较条件和机制细节放进 research_design。
只输出 JSON 对象，probes、revision_steps、cards 为数组。默认交付一张问题卡，最多 {INCUBATOR_BUDGET_DEFAULT["max_cards"]} 张。无卡时写具体的 zero_card_reason，有卡时填 null。
probes 每项含非空字符串 probe_id、operator、mechanism_key、observable_change、material_clue、falsifier。
operator 使用算子键。同一机制和区分目标共用 mechanism_key，只留首项。falsifier 写能推翻解释的观察。
revision_steps 默认只写 1 条合并审查记录，trigger 填 merged_review。
把寄宿、收费、分班等相关线索一次并入同一 research_design 的比较轴、竞争解释或观察安排。
只有可定位的硬证据动摇核心前提或确认实质撞题时才补第二轮，trigger 分别为 counterexample 或 neighbor_paper。
hard_evidence 写来源、定位与具体发现。待核线索直接进入核查清单。
每轮填写 trigger、mode、prior_question、question_changed、revised_question、reason。
禁止防御性收缩 narrow_scope_only。用 absorb_as_comparison、elevate_mechanism 或 reframe_via_neighbor 时，
填写 added_explanatory_gain 和 comparison_axis，distinguishes_explanations 填 true。
question_changed 默认 false，revised_question 填空或沿用原句。只有要解释的现象改变才填 true，并给新问句和 question_change_reason。
prior_question 原样引用本轮开始时的主问题。
defer 或 eliminate 时 question_changed 填 false、revised_question 留空，reason 写明缘由。
cards 每项含 paradigm、theory_origin、verified_change、research_question、research_design、
next_distinguishing_evidence、recommendation、statements、explanatory_score、feasibility_score。
research_question 给出最终主问题。next_distinguishing_evidence 用 1–3 条非空字符串列出最关键的下一步核查，说明查什么以及为何查。
research_design 含至少两条不同的 competing_explanations、非空的 comparison_axis 和 outcome_observation，写清比较什么和如何观察。
statements 每项含非空 text 和 kind，kind 取 {", ".join(sorted(STATEMENT_TYPES))}。
事实前提注明依据；verified_change 未核实则标明缺口。theory_origin 写明理论来源。
recommendation 取 {", ".join(sorted(_RECOMMENDATIONS))}。两个分值均为 1–5 的整数。
解释力优先，同分再按可做性排序。首位卡因材料不足而 defer 时保留其排名。
"""
