"""Effective body character budgets for an already approved chapter structure."""
import re
from collections import Counter

MIN_BODY_CHARACTERS = 1301
MAX_BODY_CHARACTERS = 19999

WEIGHTS = {
    "qualitative": dict(problem=8, literature=22, framework=14, method=7, analysis=41, conclusion=8),
    "quantitative": dict(problem=8, literature=20, framework=14, method=10, analysis=40, conclusion=8),
}


def body_count(text):
    text = re.sub(r"(?ms)^ {0,3}\[\^[^\]\n]+\]:[^\n]*(?:\n[ \t]{4}[^\n]*)*", "", text)
    text = re.sub(r"(?m)^ *(?:#|\||!\[|(?:表|图)\s*[A-Z]?\d+|注[：:]).*$", "", text)
    text = re.sub(r"\[\^[^\]\n]+\]", "", text)
    text = re.sub(r"!?\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return len(re.sub(r"[\s*_\x60]", "", text))


def plan_length(chapters, route, target=14000, *, formal=False):
    """Allocate functional budgets to extant sections without changing their order."""
    if type(target) is not int or not MIN_BODY_CHARACTERS <= target <= MAX_BODY_CHARACTERS:
        raise ValueError("正文目标须超过1,300且少于20,000有效字符")
    if formal and not 13000 <= target <= 15000:
        raise ValueError("正式正文目标须在13000—15000有效字符之间")
    minimum, maximum = (13000, 15000) if formal else (MIN_BODY_CHARACTERS, MAX_BODY_CHARACTERS)
    weights = WEIGHTS[route]
    functions = [tuple(dict.fromkeys(chapter["functions"])) for chapter in chapters]
    if not functions or any(not keys or any(key not in weights for key in keys) for keys in functions):
        raise ValueError("篇幅规划需要已确认的章节功能")
    count = Counter(key for keys in functions for key in keys)
    shares = [sum(weights[key] / count[key] for key in keys) for keys in functions]
    boundaries = [round(target * sum(shares[:i]) / sum(shares)) for i in range(len(shares)+1)]
    rows = []
    for chapter, keys, start, end in zip(chapters, functions, boundaries, boundaries[1:]):
        quota = end-start
        rows.append(dict(chapter=chapter["chapter"], functions=list(keys), target=quota,
                         minimum=round(.8*quota), maximum=round(1.2*quota)))
    return dict(unit="effective_body_characters", route=route, target=target,
                minimum=minimum, maximum=maximum, chapters=rows)


def revision_lengths(before, after):
    return {key: dict(before=value, after=after.get(key, 0),
                      decrease_review=value > 0 and after.get(key, 0) < .8*value)
            for key, value in before.items()}

def length_report(counts, plan):
    total = sum(counts.values())
    return dict(body_characters=total, minimum=plan["minimum"], maximum=plan["maximum"],
                target=plan["target"], within_range=plan["minimum"] <= total <= plan["maximum"],
                chapters=[dict(row, observed=counts.get(row["chapter"], 0))
                          for row in plan["chapters"]])


def qualitative_length(packet, target=14000, *, formal=False):
    aliases = {"case": "method", "introduction": "problem"}
    chapters = []
    for index, chapter in enumerate(packet["chapters"], 1):
        keys = chapter.get("functions") or [chapter["id"]]
        functions = [aliases.get(key, key) for key in keys]
        if chapter.get("dimension_ids") or not any(key in WEIGHTS["qualitative"] for key in functions):
            functions = ["analysis"]
        elif chapter["id"] == "framework" and not chapter.get("functions"):
            functions = ["literature", "framework"]
        name = chapter.get("title") or chapter.get("id")
        chapters.append(dict(chapter=f"{index}、{name}", functions=functions))
    return plan_length(chapters, "qualitative", target, formal=formal)

def quantitative_length(structure, target=14000, *, formal=False):
    aliases = dict(I="problem", L="literature", T="framework", D="method", R="analysis", C="conclusion")
    return plan_length([dict(chapter=row["heading"], functions=[aliases[key] for key in row["functions"]])
                        for row in structure], "quantitative", target, formal=formal)
