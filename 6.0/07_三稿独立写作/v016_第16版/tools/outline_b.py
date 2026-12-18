"""Stage 1 of writing_b (b.3): select concrete structure_library options and build outline."""
from __future__ import annotations

import re
from pathlib import Path

from ingest import DEFAULT_WORDS, FORMAL_RANGE, STRUCTURE_LIB, load_json, sha256_file, write_json

FORBIDDEN_SECTION_PATTERNS = [
    re.compile(r"证据缺项|核验门槛|核查门槛|材料缺口|可证边界|可证范围|未核实|仍未知|研究边界|资料边界|从核心概念推演[一二三四五六七八九十\d]+个"),
]
QUAL_PROPOSITION_LIST_RE = re.compile(r"命题\s*[1-9一二三四五六七八九十]|假设\s*[1-9一二三四五六七八九十]|\bH[1-9]\b")
METHOD_DEFENSIVE_RE = re.compile(
    r"需要明确说明的是|需要特别说明的是|覆盖有限|严格立足于|严格限定在|仅立足于|仅限于[^，。；\n]{0,16}所记录|可见分工|可见安排"
)
QUAL_ENUM_TASK_RE = re.compile(
    r"^\s*(?:第[一二三四五六七八九十1-9][条种个类层]|首先[，,：:]|其次[，,：:]|再次[，,：:]|最后[，,：:])"
)


def load_structure_library(route=None) -> dict:
    lib = load_json(STRUCTURE_LIB)
    return qualitative_structure(lib) if route == "qualitative" else lib


def qualitative_structure(lib: dict) -> dict:
    """Adapt a freshly loaded library for qualitative writing only."""
    lib["usage"] = "先对照冻结研究问题、文献、研究思路和经验材料，确定核心论证，再选择模块选项、章节顺序和篇幅。节内根据具体问题和材料安排叙述、比较与解释。"
    modules = lib["modules"]
    lit = modules["literature"]
    lit["goal"] = "围绕同一待解关系逐步形成判断，说明已有研究放在一起能解释什么、还有什么需要本文解释。"
    lit["grouping_requirements"]["recommended_groups"] = "2–3个独立小节，每节围绕一个核心问题展开，段落安排取决于论证与材料。"
    lit["grouping_requirements"]["within_group_logic"] = [
        "围绕实质判断组织段落，交代适用条件。分歧、互补或延伸按文献实际关系展开。",
        "几项研究可以共同支撑或修正同一个判断。需要引入另一项研究时，说清它补充的事实或它改变理解的理由。"]
    fw = modules["framework"]
    fw["goal"] = "从共同评述提出的疑问推导解释，说明它改变了已有解释的哪一步。"
    fw["forbidden"][1] = "分析层次需要明确的推导依据，不能仅凭材料分组确定。"
    fw["qualitative_derivation_options"]["4"] = "跨研究推导：将一项研究的发现带入另一项解释，重新判断其前提、过程或适用条件。"
    fw["qualitative_concept_anchored_steps"] = [
        "提出解释关系，选择能说清关系的概念。已有概念足够时直接沿用。",
        "交代推导依据及另一种合理解释，说明两种解释在什么情形下会有不同理解。",
        "分析层次用来组织追问。实质发现、例外及解释的修正由经验章节展开。"]
    ana = modules["analysis"]
    ana["qualitative_structure_options"]["3"] = "围绕同一关系作跨案或跨层次比较，允许数章共同回答一个问题。"
    ana["rules"] = ["仅结构1按层对应。结构2沿时间展开，结构3按比较展开。",
                    "用人物行动和事件过程检验解释，遇到反例可以改变原判断。"]
    ana.pop("qualitative_internal_steps")
    ana["qualitative_development_options"] = [
        "需要完整经过才能理解人物行动或关键转折时，先叙述相关经历，等事实充分建立后再分析。",
        "后续事实可以补足、限制或改变前面形成的理解。需要区分解释时，可并列呈现可比的经历，再说明比较所得。",
    ]
    return lib


ARGUMENT_PLAN = """围绕冻结的 clean_brief.research_question 生成社会学论文细纲。研究问题、事实和来源保持不变。
在本次生成中先对照文献与经验材料，形成贯穿全文的一个核心论证。用 core_argument 具体回答原问题，说明在何种条件下哪种关系为何成立或仍待检验，区分已有认识、本文推断和证据所及。先想清回答它需要哪些判断、各自依据和彼此依赖，再选结构库选项、排章节和分配篇幅。
综述归结出已有解释留下的具体疑问，理论推导直接回应它，方法说明怎样用材料区分可能的解释，经验分析据实保留、限定或修正解释，结论据此回答开篇同一问题，说明改变了对哪项已有研究的理解。
章、节的 goal 写明各自为这个回答解决什么问题，作出哪项不可省的判断或提供什么依据。transition 交代实际的论证关系。递进时说明上一章形成了什么认识、仍不能解释什么、为什么需要下一章。并列比较时说明共同问题、比较对象与可比依据、各自独有的贡献，以及在哪里合起来才能作出什么判断。两种组织可混用，不把相邻或时间先后当作推导。"""

QUANTITATIVE_ARGUMENT_PLAN = """围绕冻结的 clean_brief.research_question 生成社会学论文细纲。研究问题、事实和来源保持不变。
在本次生成中先对照文献与经验材料，形成贯穿全文的一个核心论证。用 core_argument 具体回答原问题，说明在何种条件下哪种关系为何成立或仍待检验，区分已有认识、本文推断和证据所及。先想清回答它需要哪些判断、各自依据和彼此依赖，再选结构库选项、排章节和分配篇幅。
综述归结出已有解释留下的具体疑问，理论推导直接回应它，方法说明怎样用材料区分可能的解释，经验分析据实保留、限定或修正解释，结论据此回答开篇同一问题，说明改变了对哪项已有研究的理解。
章、节的 goal 写明各自为这个回答解决什么问题，作出哪项不可省的判断或提供什么依据。transition 交代实际的论证关系。递进时说明上一章形成了什么认识、仍不能解释什么、为什么需要下一章。并列比较时说明共同问题、比较对象与可比依据、各自独有的贡献，以及在哪里合起来才能作出什么判断。两种组织可混用，不把相邻或时间先后当作推导。
paragraphs.task 写具体的学术任务，交代用哪项研究的何种发现、哪段行动与互动或哪个模型的结果，怎样比较、推断或限定本节判断。保留关键条件和事实细节，用同段 sources 字符串列表记录输入已有的文献与页段、材料文件与位置或表列及结果编号，不补造定位。任务和过渡供起草时理解论证，勿预写正文套句。"""

PARAGRAPH_PLAN = """节内 paragraphs 是论证内容集合，与自然段数量无关。每项用 argument 记录实质判断或待解问题，evidence 记录文献发现、行动经过或模型结果，reasoning 记录推导和比较条件，sources 用字符串列表保留已有出处与定位。可用 question 和 relation 标明疑问与上下文关系。事实条件和不确定性随内容保留。只有给编辑的操作提醒才放入 editorial_notes，其他字段不写防错指令。不要预写正文。考察发现是否改变对原问题的理解，也可留意同一安排如何带来不同后果，不强求反常。"""

QUALITATIVE_SECTION_PLAN = """先用 composition_note（字符串）把自己怎样想明白本节的问题，具体、充分地讲给写作者听。说清什么现象或已有判断值得追问，已知事实解释到了哪里，哪处还有疑问，后来哪些发现或经历使原来的理解得到补充、修正或分化。取掉人名、作者和篇名，仍应读得出疑问如何从事实或解释里长出来，后面的内容为什么在这里出现。按本节实际推理自由展开。事情的经过有助于理解行动时，可以连着写到转折处再分析。比较能辨明解释时，说清比较的依据。后来的发现使先前细节有了新含义时，可以回头解释。
再据 composition_note 用 argument_units（列表）落实同一论证。以需要交代的发现、过程或判断组织单元，几组文献或案例可以共同建立、限定或改变一个判断，同一经历也可以连续叙述。每项只用 purpose、development 和 sources。purpose 用字符串说明本项推进了本节的哪处问题。development 用字符串写清要展开的事实、发现、行动及其如何影响相关判断。sources 用字符串列表保留已有出处与定位，无需引用时可用空列表。论证单元与自然段数量无关，保留事实条件和不确定性。定性细纲使用这两个字段组织每节内容，不预写正文，不输出 paragraphs。"""

OUTLINE_OUTPUT = """输出前在本次生成内自检。试删一章或一节，全文会失去哪项必要依据或判断？试换顺序，递进部分是否用到了尚未建立的前提？并列部分可以换序，但要能指出删去一方会损失什么比较。再从结论倒查证据、理论和综述是否仍回答原问题。合并重复内容，调整脱离主线的安排，补足推理或收窄判断，不输出自检过程。
只输出合法 JSON，包含 title, route, target_words, core_concept, framework_layers, core_argument, selections, chapters。"""


FUNCTION_TITLES = {"problem": "问题提出", "literature": "文献评述", "framework": "分析框架",
                   "method": "研究材料与分析方法", "conclusion": "结论与讨论"}
TITLE_RULE = ("独立功能章依次使用" + "、".join(FUNCTION_TITLES.values()) +
              "。研究方法后、结论前的经验章按内容命名。问题提出连贯成文，不设小标题，节内思路仍保留在细纲中。")


def academic_outline(plan):
    from copy import deepcopy
    plan = deepcopy(plan)
    plan["heading_policy"] = "qualitative_academic_v1"
    for ch in plan["chapters"]:
        modules = _chapter_modules(ch)
        if len(modules) == 1:
            ch["title"] = FUNCTION_TITLES.get(next(iter(modules)), ch["title"])
    return plan


LOGIC_MODE = "qualitative_logic_v1"
LOGIC_PLAN_INSTRUCTION = """在同一次生成中先完成逻辑大纲，再依据已定大纲编写细纲。JSON 的第一个字段是独立对象 logic_plan，按以下顺序填写：
- question：照录冻结研究问题。
- perspectives：字符串列表，按论证需要排列已有文献视角，交代相关研究及其解释。后一组研究回应前一组遗留的疑问。
- review：共同评述。把这些解释放回同一问题，比较各自的贡献、适用条件和彼此关系，归结合起来已经能够解释什么。
- gap：据此明确指出仍难解释的具体关系及其困难所在。
- response：直接说明分析框架怎样回应上述解释困难，明确解释要补充或修正哪一步。
- dimensions：对象列表，每项包含 name（维度名称）、explanation（解释任务、推导依据及与邻近维度的关系）和 chapter（对应经验章的整数章号，从5开始）。维度数量由论证需要决定，至少两个。
- answer：据经验材料拟定对同一研究问题的实质回答，交代判断成立的条件与限度。
细纲落实此大纲。综述末尾的论证单元完成共同评述并引出解释困难，框架开头接续这一困难并展开回应，允许多个自然段共同完成每项论证。前四章分别安排独立功能章，依次为问题提出、文献评述、分析框架、研究材料与分析方法，末章为结论与讨论。问题提出的 sections 仅为内部写作安排，成文不显示小标题。
分析框架每个维度各有一节，按大纲顺序排列，节标题与维度 name 一致，在首个维度节的开头交代整体回应。framework_layers 的 layer 也按相同顺序使用这些名称。方法后、结论前，每个维度分别对应一个独立经验章，经验章标题按内容拟定。各经验章在 goal 标明本章的解释任务，通往下一经验章的 transition 写清已确立的认识和尚待解释的关系。各节具体叙述和比较可跨段递进，由材料决定展开方式。附齐其他细纲字段。"""


def qualitative_instruction(target_words: int, *, logic_mode: bool = False) -> str:
    output = OUTLINE_OUTPUT
    opening = ""
    mapping = "按层展开时各层分别对应独立章或大节。"
    if logic_mode:
        opening = LOGIC_PLAN_INSTRUCTION + "\n"
        mapping = "各维度分别对应独立经验章。"
        output = output.replace("包含 title", "包含 logic_plan, title")
    return f"""{opening}{ARGUMENT_PLAN}
{QUALITATIVE_SECTION_PLAN}
{TITLE_RULE}
先读文献与经验，再定框架和章节。比较不同解释时保留既有研究中最有说服力的版本，不把作者未讨论的关系当成作者否定的关系。design_summary 中的设计事实沿用，分析维度与 provisional_explanations 仅供比较，可合并、调整或放弃。
从最接近的研究出发，准确说明已有解释在什么条件下成立。把相关发现放到同一个解释问题上，说明它们合起来补充了哪些条件、改变了哪一步推断，或支持何种不同解释。据此指出尚待解释的具体关系。摘要只支持其明确陈述的内容，区分原文判断与本文推论。
把可能的解释放回同一批材料比较，留意哪段经历会使判断不同。优先选择既能解释关键事实又能推进原有认识的主线。换地区、换对象或并列几种理论本身不构成贡献。若已有解释已经适用，就说明材料澄清了什么过程或边界，无需虚构冲突或创新。
在 selections.literature.reason 标明关键文献的作者和年份，概括最接近的解释及共同评述，在 selections.framework.reason 说明本文如何接续该疑问及为何选择这一解释。在相关小节交代综述怎样提出这个疑问、框架怎样据此推导。core_argument 是待展开的中心判断，core_concept 可沿用既有概念，framework_layers 用 layer 和 derivation 记录至少两个相关的分析问题及推导。引言提出疑问，框架推导关系，把个案结局和实质发现留给经验分析。
再选 structure_library 的选项，含 framework.qualitative_logic、framework.derivation_mode 和 analysis.structure。按既有比例分配约 {target_words} 字，综述与框架合计24%–34%。综述分2–3节。方法交代取材与分析。经验章先讲清行动和互动，再用比较推进或修正解释。结论回到共同评述。
框架只清晰界定一次核心概念。{mapping}依据材料选择人物历程、事件过程、跨案比较或混合叙事。为关键人物保留完整经历和互动，避免按理论标签切碎同一件事。章、节标题凝练学术，避免口语问句、操作说明、比喻和拟人。
{output}"""


def build_outline_request(
    work_dir: str | Path, *, target_words: int = DEFAULT_WORDS, logic_mode: bool = True
) -> dict:
    """Build a clean, concise outline generation request driven by structure_library v3 (b.3)."""
    work = Path(work_dir).resolve()
    brief = load_json(work / "clean_brief.json")
    route = brief["route"]
    lib = load_structure_library(route)

    compact_brief = dict(brief)
    compact_brief["raw_case_texts"] = [
        {"file": row["file"], "chars": row["chars"], "excerpt": row["text"][:1500]}
        for row in brief.get("raw_case_texts", [])
    ]

    if route == "qualitative":
        compact_brief["provisional_explanations"] = compact_brief.pop("propositions_or_hypotheses", [])
        instruction = qualitative_instruction(target_words, logic_mode=logic_mode)
        if logic_mode:
            modules = lib["modules"]
            modules["literature"]["goal"] = "让后一组研究回应前一组留下的问题，最后共同评述各组解释合起来仍待解释的关系。"
            modules["analysis"]["rules"][0] = "各经验章分别承接一个框架维度，章内可用过程叙述或比较展开。"
    else:
        instruction = (
            f"{QUANTITATIVE_ARGUMENT_PLAN}\n"
            "严格依据 structure_library 和 clean_brief，按上述论证需要为各模块选择具体选项。\n"
            "要求：\n"
            "1. 严格服从已定研究问题，不擅自改题；按结构库给定板块占比分配各章目标字数，确保文献综述与分析框架合计占全篇约 24%–34%。\n"
            "2. 文献综述必须拆分为 2–3 个独立小节（每组一个核心议题，每节安排 3–5 段，在每组内部展开同意、反对、继承、并列等文献关系），不得压进单个小节。\n"
            "3. 在 selections.literature.reason 交代关键文献及待解疑问，在 selections.framework.reason 说明由此推导预期的依据，选择 framework.derivation、framework.goal 和 analysis.structure。清晰界定核心概念一次，写明各层推导及其对应的分析章或大节。\n"
            "4. 保留 propositions_or_hypotheses 中的冻结假设及方向。理论预期、检验目标与实际结果严格区分，不按结果倒改假设。每项检验说明针对哪一预期、用什么比较区分解释，多个检验共同回答什么问题。\n"
            "5. 仅据 quantitative_results 中已有结果逐项讨论假设，保留效应大小、不确定性及不显著或相反结果，区分探索性发现与预设检验、关联与因果。缺少相应结果时只安排待检验的问题和判别依据，core_argument 与结论均不得预判。\n"
            "6. 方法部分聚焦对象与样本选择、数据收集及适用性、变量编码与测量、模型和识别策略，禁止单设“研究边界/资料边界”小节，禁止写“覆盖有限、本文严格立足于……”之类的防御性免责话术；章节与小节标题须凝练学术，避免口语问句或“从核心概念推演三个分析层次”之类说明书式标题；不要使用比喻或拟人。\n"
            f"7. 目标全文字数约 {target_words} 字。\n"
            f"{OUTLINE_OUTPUT}"
        )
    lower, upper = (16000, 20000) if route == "qualitative" else FORMAL_RANGE
    if lower <= target_words <= upper:
        instruction += f"\n正文常规篇幅为{lower:,}–{upper:,}有效字符，按结构库比例和实际论证需要配置各章。"
    request = {
        "stage": "writing_b3_outline",
        "route": route,
        "target_words": target_words,
        "instruction": instruction,
        "structure_library": lib,
        "clean_brief": compact_brief,
    }
    if route == "qualitative" and logic_mode:
        request["outline_mode"] = LOGIC_MODE
    write_json(work / "outline_request.json", request)
    return request


def _chapter_modules(ch: dict) -> set[str]:
    mod = ch.get("module")
    if isinstance(mod, str) and mod.strip():
        return {mod.strip()}
    if isinstance(mod, list):
        return {str(m).strip() for m in mod if str(m).strip()}
    return set()


def _point_text(para):
    if not isinstance(para, dict):
        return str(para)
    return " ".join(str(para[key]) for key in
                    ("question", "argument", "evidence", "reasoning", "relation", "task") if para.get(key))


def _uses_argument_units(section: dict, route: str) -> bool:
    return route == "qualitative" and ("composition_note" in section or "argument_units" in section)


def _validate_argument_units(section: dict, location: str) -> list[str]:
    errors = []
    note = section.get("composition_note")
    if not isinstance(note, str) or not note.strip():
        errors.append(f"{location}缺少写作思路 composition_note")
    units = section.get("argument_units")
    if not isinstance(units, list) or not units:
        errors.append(f"{location}缺少论证单元 argument_units")
        return errors
    for index, unit in enumerate(units, 1):
        if not isinstance(unit, dict):
            errors.append(f"{location}第{index}个论证单元须为对象")
            continue
        for field in ("purpose", "development"):
            value = unit.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{location}第{index}个论证单元缺少 {field}")
        sources = unit.get("sources")
        if not isinstance(sources, list) or any(not isinstance(source, str) for source in sources):
            errors.append(f"{location}第{index}个论证单元的 sources 须为字符串列表")
    return errors


def _has_text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _validate_logic_plan(outline: dict, question: str | None) -> list[str]:
    plan = outline.get("logic_plan")
    if not isinstance(plan, dict):
        return ["定性写作须先完成逻辑大纲 logic_plan"]

    errors = []
    for field in ("question", "review", "gap", "response", "answer"):
        if not _has_text(plan.get(field)):
            errors.append(f"逻辑大纲缺少 {field}")
    if _has_text(question) and _has_text(plan.get("question")) and plan["question"].strip() != question.strip():
        errors.append("逻辑大纲 question 须沿用冻结研究问题")
    perspectives = plan.get("perspectives")
    if not isinstance(perspectives, list) or not perspectives or not all(map(_has_text, perspectives)):
        errors.append("逻辑大纲 perspectives 须为非空字符串列表")

    dimensions = plan.get("dimensions")
    if not isinstance(dimensions, list) or len(dimensions) < 2:
        errors.append("逻辑大纲须有至少两个分析维度")
        return errors
    names = []
    for index, dimension in enumerate(dimensions, 5):
        if not isinstance(dimension, dict):
            errors.append(f"经验第{index}章对应的维度须为对象")
            continue
        if not _has_text(dimension.get("name")) or not _has_text(dimension.get("explanation")):
            errors.append(f"经验第{index}章对应的维度须有名称和推导说明")
        else:
            names.append(dimension["name"].strip())
        chapter = dimension.get("chapter")
        if type(chapter) is not int or chapter != index:
            errors.append(f"逻辑大纲维度须按顺序对应经验第{index}章")
    if len(set(names)) != len(names):
        errors.append("分析维度名称须各不相同")

    chapters = outline.get("chapters")
    if not isinstance(chapters, list) or any(not isinstance(ch, dict) for ch in chapters):
        return errors + ["细纲 chapters 须为章节对象列表"]
    functions = ["problem", "literature", "framework", "method"] + ["analysis"] * len(dimensions) + ["conclusion"]
    if [_chapter_modules(ch) for ch in chapters] != [{module} for module in functions]:
        return errors + ["细纲须依次设置前四个独立功能章、每个维度的独立经验章及结论与讨论"]
    for chapter, module in zip(chapters, functions):
        if module in FUNCTION_TITLES and chapter.get("title") != FUNCTION_TITLES[module]:
            errors.append(f"{module} 章标题须为「{FUNCTION_TITLES[module]}」")
    sections = chapters[2].get("sections")
    if (not isinstance(sections, list) or len(sections) != len(dimensions)
        or [str(sec.get("title", "")).strip() for sec in sections if isinstance(sec, dict)] != names):
        errors.append("分析框架各节标题须按顺序对应逻辑大纲各维度")
    layers = outline.get("framework_layers")
    if (not isinstance(layers, list) or len(layers) != len(dimensions)
        or [str(layer.get("layer", "")).strip() for layer in layers
            if isinstance(layer, dict) and _has_text(layer.get("derivation"))] != names):
        errors.append("framework_layers 须按顺序对应逻辑大纲各维度并提供推导")
    for index, chapter in enumerate(chapters[4:-2], 5):
        if not _has_text(chapter.get("transition")):
            errors.append(f"经验第{index}章缺少到下一经验章的论证过渡 transition")
    return errors


def validate_outline(
    outline: dict, route: str | None = None, *, require_logic: bool = False, question: str | None = None
) -> list[str]:
    """Deterministically validate structure_library v3 selections, concept derivation, 1-to-1 mapping, and ratios."""
    errors: list[str] = []
    actual_route = route or outline.get("route") or "qualitative"
    logic_mode = actual_route == "qualitative" and (require_logic or "logic_plan" in outline)
    if logic_mode:
        errors.extend(_validate_logic_plan(outline, question))
    lib = load_structure_library(actual_route)["modules"]
    if actual_route not in {"qualitative", "quantitative"}:
        errors.append(f"不支持的研究路线: {actual_route}")

    if not str(outline.get("title", "")).strip():
        errors.append("缺少论文标题 title")
    if not str(outline.get("core_argument", "")).strip():
        errors.append("缺少全文核心判断 core_argument")

    fw_layers = outline.get("framework_layers")
    if actual_route == "qualitative":
        if not str(outline.get("core_concept", "")).strip():
            errors.append("定性细纲必须声明紧扣分析框架的核心概念 core_concept")
        if not isinstance(fw_layers, list) or len(fw_layers) < 2:
            errors.append("定性细纲必须填写从核心概念推演出的 framework_layers（至少 2 层）")

    sel = outline.get("selections")
    if not isinstance(sel, dict):
        errors.append("缺少结构库选项 selections")
        return errors

    # Module 1: problem
    prob = sel.get("problem", {})
    if prob.get("entry") not in lib["problem"]["entry_options"]:
        errors.append("问题提出未选定合法的切入方式（A/B/C/D）")
    if str(prob.get("question_type")) not in lib["problem"]["question_type_options"]:
        errors.append("问题提出未选定合法的发问类型（1/2/3）")
    if str(prob.get("significance")) not in lib["problem"]["significance_options"]:
        errors.append("问题提出未选定合法的理论意义定位（1/2/3/4）")

    # Module 2: literature
    lit = sel.get("literature", {})
    if lit.get("organization") not in lib["literature"]["organization_options"]:
        errors.append("文献综述未选定合法的组织结构（A/B/C/D）")
    if str(lit.get("contribution_position")) not in lib["literature"]["contribution_position_options"]:
        errors.append("文献综述未选定合法的贡献安放位置（1/2）")

    # Module 3: framework
    fw = sel.get("framework", {})
    if actual_route == "quantitative":
        if str(fw.get("derivation")) not in lib["framework"]["quantitative_derivation_options"]:
            errors.append("定量理论推导未选定合法方式（1/2/3）")
        if str(fw.get("goal")) not in lib["framework"]["quantitative_goal_options"]:
            errors.append("定量假设检验目标未选定合法类型（1/2/3）")
    else:
        if str(fw.get("qualitative_logic")) not in lib["framework"]["qualitative_logic_options"]:
            errors.append("定性研究逻辑未选定合法模式（1/2/3）")
        if str(fw.get("derivation_mode")) not in lib["framework"]["qualitative_derivation_options"]:
            errors.append("定性分析框架未选定合法的概念推演方式 derivation_mode（1/2/3/4）")

    # Module 5: analysis
    ana = sel.get("analysis", {})
    if actual_route == "quantitative":
        if str(ana.get("structure")) not in lib["analysis"]["quantitative_structure_options"]:
            errors.append("定量分析结构未选定合法类型（1/2/3）")
    else:
        if str(ana.get("structure")) not in lib["analysis"]["qualitative_structure_options"]:
            errors.append("定性分析章节组织未选定合法方式（1/2/3）")

    # Module 6: conclusion
    conc = sel.get("conclusion", {})
    if str(conc.get("policy")) not in lib["conclusion"]["policy_options"]:
        errors.append("结论与讨论未选定是否包含政策启示（1/2）")

    chapters = outline.get("chapters")
    if not isinstance(chapters, list) or len(chapters) < 4:
        errors.append("细纲章节数不足（至少需要4章）")
        return errors

    modules_covered = set()
    lit_section_count = 0
    lit_fw_words = 0
    total_target_words = 0
    analysis_chapters: list[dict] = []

    for idx, ch in enumerate(chapters, 1):
        if not isinstance(ch, dict):
            errors.append(f"第{idx}章须为对象")
            continue
        title = str(ch.get("title", "")).strip()
        if not title:
            errors.append(f"第{idx}章缺少标题")
        for pat in FORBIDDEN_SECTION_PATTERNS:
            if pat.search(title):
                errors.append(f"第{idx}章标题包含禁止的审计/边界表述: {title}")
        mods = _chapter_modules(ch)
        modules_covered.update(mods)
        if "analysis" in mods:
            analysis_chapters.append(ch)

        ch_words = ch.get("target_words") or 0
        if isinstance(ch_words, (int, float)) and ch_words > 0:
            total_target_words += ch_words
            if mods & {"literature", "framework"}:
                lit_fw_words += ch_words

        if not str(ch.get("goal", "")).strip():
            errors.append(f"第{idx}章缺少章节论证目标 goal")
        sections = ch.get("sections", [])
        if not isinstance(sections, list) or not sections:
            errors.append(f"第{idx}章缺少分节安排 sections")
            continue

        # Count literature sections
        if "literature" in mods and "framework" not in mods:
            lit_section_count += len(sections)
        elif "literature" in mods and "framework" in mods:
            lit_in_ch = sum(
                1 for sec in sections
                if isinstance(sec, dict) and (sec.get("role") == "literature"
                    or (sec.get("role") != "framework" and "框架" not in str(sec.get("title", ""))))
            )
            lit_section_count += lit_in_ch

        for s_idx, sec in enumerate(sections, 1):
            if not isinstance(sec, dict):
                errors.append(f"第{idx}章第{s_idx}节须为对象")
                continue
            if logic_mode and not _uses_argument_units(sec, actual_route):
                errors.append(f"第{idx}章第{s_idx}节须提供写作思路和论证单元")
            stitle = str(sec.get("title", "")).strip()
            if not stitle:
                errors.append(f"第{idx}章第{s_idx}节缺少标题")
            for pat in FORBIDDEN_SECTION_PATTERNS:
                if pat.search(stitle):
                    errors.append(f"第{idx}章第{s_idx}节标题包含禁止的审计/边界表述: {stitle}")
            if actual_route == "qualitative" and QUAL_PROPOSITION_LIST_RE.search(stitle):
                errors.append(f"定性细纲禁止使用定量式命题编号标题: {stitle}")
            if _uses_argument_units(sec, actual_route):
                invalid = _validate_argument_units(sec, f"第{idx}章第{s_idx}节")
                if invalid:
                    errors.extend(invalid)
                    continue
                # Apply existing content checks to either format, never to source labels.
                paras = [sec["composition_note"]] + [
                    unit["development"] + " " + unit["purpose"] for unit in sec["argument_units"]
                ]
            else:
                paras = sec.get("paragraphs", [])
            if not isinstance(paras, list) or not paras:
                errors.append(f"第{idx}章第{s_idx}节缺少段落任务 paragraphs")
                continue

            enum_task_hits = 0
            for para in paras:
                ptxt = para.get("task", "") if isinstance(para, dict) else str(para)
                if actual_route == "qualitative" and QUAL_PROPOSITION_LIST_RE.search(ptxt):
                    errors.append(f"定性细纲禁止使用定量式命题清单表述（{stitle}）: {ptxt[:40]}")
                if "method" in mods and METHOD_DEFENSIVE_RE.search(ptxt):
                    errors.append(f"方法章禁止防御性免责表述（{stitle}）: {ptxt[:40]}")
                if actual_route == "qualitative" and "analysis" in mods and QUAL_ENUM_TASK_RE.search(ptxt):
                    enum_task_hits += 1
            if enum_task_hits >= 2:
                errors.append(f"定性经验分析细纲禁止分点贴标签罗列（{stitle} 出现 {enum_task_hits} 段连续枚举开头）")

    required_modules = {"problem", "literature", "framework", "method", "analysis", "conclusion"}
    missing = required_modules - modules_covered
    if missing:
        errors.append(f"细纲未覆盖全部核心模块: {', '.join(sorted(missing))}")

    if lit_section_count < 2:
        errors.append(f"文献综述必须拆分为至少2个独立分组小节（当前仅 {lit_section_count} 节）")

    if actual_route == "qualitative" and isinstance(fw_layers, list) and len(fw_layers) >= 2:
        layer_n = len(fw_layers)
        if str(ana.get("structure")) == "1":
            ch_n = len(analysis_chapters)
            sec_n = len(analysis_chapters[0].get("sections", [])) if ch_n == 1 else -1
            if ch_n != layer_n and sec_n != layer_n:
                errors.append(
                    f"定性框架推演出 {layer_n} 层，后文经验分析应一一对应设为 {layer_n} 个独立章节"
                    f"（或单分析章下 {layer_n} 个平行大节），当前为 {ch_n} 章"
                )

    if total_target_words > 0:
        lf_ratio = lit_fw_words / total_target_words
        if lf_ratio < 0.22:
            errors.append(f"文献综述与分析框架目标篇幅占比过低（{lf_ratio*100:.1f}%，建议 24%–34%，最低不低于 22%）")

    return errors


def render_outline_markdown(outline: dict) -> str:
    """Render validated outline JSON to human-readable Markdown."""
    route = outline.get("route") or "qualitative"
    lib = load_structure_library(route)["modules"]
    sel = outline.get("selections", {})
    total_w = sum(ch.get("target_words", 0) for ch in outline.get("chapters", []) if isinstance(ch.get("target_words"), (int, float)))
    lines = [
        f"# {outline.get('title', '未命名细纲')}（写作b.3细纲）",
        "",
        f"- **研究路线**：{outline.get('route', '')}",
        f"- **目标篇幅**：约 {outline.get('target_words', total_w)} 字",
    ]
    if outline.get("core_concept"):
        lines.append(f"- **核心概念**：{outline.get('core_concept')}")
    lines.append(f"- **全文核心判断**：{outline.get('core_argument', '')}")

    fw_layers = outline.get("framework_layers")
    if isinstance(fw_layers, list) and fw_layers:
        heading = "分析问题与推导依据" if outline.get("route") == "qualitative" else "核心概念推演出的分析层次（与经验分析一一对应）"
        lines.extend(["", f"## {heading}", ""])
        for i, item in enumerate(fw_layers, 1):
            if isinstance(item, dict):
                lines.append(f"{i}. **{item.get('layer', '')}**：{item.get('derivation', '')}")
            else:
                lines.append(f"{i}. {item}")

    lines.extend(["", "## 结构库选项选定（b.3）", ""])

    p = sel.get("problem", {})
    lines.append(f"- **问题提出**：切入方式={p.get('entry')}（{lib['problem']['entry_options'].get(p.get('entry'), '')}）；"
                 f"发问类型={p.get('question_type')}；理论意义={p.get('significance')}。理由：{p.get('reason', '')}")
    l = sel.get("literature", {})
    lines.append(f"- **文献综述**：组织结构={l.get('organization')}（{lib['literature']['organization_options'].get(l.get('organization'), '')}）；"
                 f"贡献位置={l.get('contribution_position')}。理由：{l.get('reason', '')}")
    f = sel.get("framework", {})
    if outline.get("route") == "quantitative":
        lines.append(f"- **理论框架与假设**：推导方式={f.get('derivation')}；假设检验目标={f.get('goal')}。理由：{f.get('reason', '')}")
    else:
        ql = str(f.get("qualitative_logic", ""))
        dm = str(f.get("derivation_mode", ""))
        lines.append(
            f"- **理论框架**：定性逻辑={ql}（{lib['framework']['qualitative_logic_options'].get(ql, '')}）；"
            f"概念推演方式={dm}（{lib['framework']['qualitative_derivation_options'].get(dm, '')}）。理由：{f.get('reason', '')}"
        )
    a = sel.get("analysis", {})
    if outline.get("route") == "quantitative":
        lines.append(f"- **实证分析**：结构={a.get('structure')}。理由：{a.get('reason', '')}")
    else:
        qs = str(a.get("structure", ""))
        lines.append(f"- **经验分析**：章节组织={qs}（{lib['analysis']['qualitative_structure_options'].get(qs, '')}）。理由：{a.get('reason', '')}")
    c = sel.get("conclusion", {})
    lines.append(f"- **结论与讨论**：政策启示={c.get('policy')}（{lib['conclusion']['policy_options'].get(str(c.get('policy', '')), '')}）。理由：{c.get('reason', '')}")

    lines.extend(["", "## 篇幅分布规划", ""])
    for idx, ch in enumerate(outline.get("chapters", []), 1):
        cw = ch.get("target_words", 0)
        pct = f"（{cw / total_w * 100:.1f}%）" if total_w and cw else ""
        lines.append(f"- 第{idx}章 {ch.get('title', '')}：约 {cw} 字{pct}［模块：{ch.get('module')}］")

    lines.extend(["", "## 章节与段落递进细纲", ""])
    for idx, ch in enumerate(outline.get("chapters", []), 1):
        lines.append(f"### 第{idx}章 {ch.get('title', '')}（约 {ch.get('target_words', '')} 字）")
        lines.append(f"- **对应模块**：{ch.get('module')}")
        lines.append(f"- **本章论证目标**：{ch.get('goal', '')}")
        if ch.get("transition"):
            lines.append(f"- **向下一章过渡**：{ch.get('transition')}")
        lines.append("")
        for s_idx, sec in enumerate(ch.get("sections", []), 1):
            role_tag = f"［{sec.get('role')}］" if sec.get("role") else ""
            if "logic_plan" not in outline or idx != 1:
                lines.append(f"#### {idx}.{s_idx} {sec.get('title', '')}{role_tag}")
            if sec.get("goal"):
                lines.append(f"- 本节目标：{sec.get('goal')}")
            if _uses_argument_units(sec, route):
                lines.extend(["", f"**写作思路**　{sec['composition_note']}", "", "**论证单元**", ""])
                for unit in sec["argument_units"]:
                    lines.append(f"- **{unit['purpose']}**　{unit['development']}")
                    if unit["sources"]:
                        lines.append(f"  依据：{'；'.join(unit['sources'])}")
                lines.append("")
                continue
            for p_idx, para in enumerate(sec.get("paragraphs", []), 1):
                if isinstance(para, dict):
                    task = para.get("task", "")
                    sources = "、".join(para.get("sources", []))
                    extra = f" [依据：{sources}]" if sources else ""
                    lines.append(f"  {p_idx}. {task}{extra}")
                else:
                    lines.append(f"  {p_idx}. {para}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def save_outline(work_dir: str | Path, outline: dict) -> dict:
    """Validate and freeze outline JSON + Markdown."""
    work = Path(work_dir).resolve()
    brief = load_json(work / "clean_brief.json")
    request_path = work / "outline_request.json"
    require_logic = (
        brief["route"] == "qualitative"
        and request_path.is_file()
        and load_json(request_path).get("outline_mode") == LOGIC_MODE
    )
    errors = validate_outline(
        outline, route=brief["route"], require_logic=require_logic, question=brief.get("research_question")
    )
    if not errors and brief["route"] == "qualitative" and all(
        "composition_note" in s for ch in outline["chapters"] for s in ch["sections"]
    ):
        outline = academic_outline(outline)
    result = {"status": "passed" if not errors else "invalid", "errors": errors}
    if not errors:
        json_path = write_json(work / "outline.json", outline)
        md_path = work / "细纲.md"
        md_path.write_text(render_outline_markdown(outline), encoding="utf-8")
        result["outline_json"] = str(json_path)
        result["outline_md"] = str(md_path)
        result["outline_sha256"] = sha256_file(json_path)
        if brief["route"] == "qualitative" and "logic_plan" in outline:
            result["logic_plan_json"] = str(write_json(work / "logic_plan.json", outline["logic_plan"]))
    write_json(work / "outline_check.json", result)
    return result
