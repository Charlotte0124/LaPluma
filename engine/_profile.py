# -*- coding: utf-8 -*-
"""讲义「详细程度」档案：把「讲多细」从散落在提示词里的数字，收成一份可调的权重表。

为什么单独一个文件
    2026-12-06 用户要求：单本默认出中英两份；以后要能自己调「生成内容的权重」。
    如果权重继续硬写在 _SYS_ZH / _SYS_EN 的规则句里，界面想做滑杆就得去改提示词字符串，
    改一处漏一处。这里只做三件事：
      · 定义三档预设（compact / standard / detailed）与每个旋钮的目标值；
      · 把目标值翻译成一段「补充要求」，追加到系统提示词末尾；
      · 把实际用的档位与权重记进 LESSON（data["profile"]），下次生成/升级能认出来。

边界（明写）
    · compact 就是现在线上跑的那套规则，prompt_block 返回空串——不改变既有成品的提示词。
    · 内容门（单段 ≤210 字、术语首现附英、术语表 ≥20 条…）是红线，不随档位放宽；
      档位只加「段数 / 例题 / 图 / 术语 / 自测」这些可加不减的量。
    · 权重只影响「模型写什么」，不影响版式；同一份数据重渲染页数不变。

与代码的对应
    engine/_draft.py   draft(detail=...)     读档位、拼提示词、落盘 data["profile"]
    engine/_make.py    渲染                 不读档位（版式与内容分开）
    ui/server.py       /api/generate        把档位从界面带进来
"""
from __future__ import annotations

LEVELS = ("compact", "standard", "detailed")
RANK = {name: i for i, name in enumerate(LEVELS)}
# 2026-12-06 用户：界面只留「标准 / 详细」。compact 保留成内部兼容名：
# 旧稿（没有 profile 字段）仍按 compact 认，升级时才能知道是从哪一档往上走。
DEFAULT = "standard"

# 8 个旋钮：以后界面的滑杆就绑这几个键（0-100）。预设只是它们的取值。
KNOBS = [
    ("depth", "讲解深度", "每节展开几层：定义 → 为什么 → 怎么用 → 易错点"),
    ("breadth", "覆盖广度", "课件里的次要知识点要不要也成节"),
    ("examples", "例题密度", "每个内容节放几道例题 / 计算 / 操作步骤"),
    ("figures", "原件图密度", "每个内容节引用几张课件原图"),
    ("terms", "术语密度", "术语表条数与正文术语展开程度"),
    ("exercises", "自测密度", "自测题数量与是否加综合题"),
    ("code", "代码与公式", "代码块 / 推导步骤的详细程度"),
    ("structure", "层次结构", "小标题、要点列表、前后节呼应的密度"),
]

# 预设：数值是给 prompt_block 用的目标，不是内容门阈值。
# compact 与现有 _SYS_ZH/_SYS_EN 的规则一致；standard / detailed 只加不减。
PRESETS = {
    "compact": {
        "depth": 30, "breadth": 55, "examples": 35, "figures": 30,
        "terms": 35, "exercises": 40, "code": 35, "structure": 35,
        "targets": {
            "sections": (8, 12),
            "points": (2, 3),
            "paragraphs": (2, 4),
            "para_chars": 120,
            "examples_per_section": 1,
            "example_steps": (1, 2),
            "glossary_min": 20,
            "quiz": (3, 6),
            "figs_per_section": 1,
            "fig_cap": 40,
            "cites_per_section": 1,
            "note_chars": (14, 28),
            "eq_min": 0,
            "extras": [],
        },
    },
    "standard": {
        "depth": 55, "breadth": 70, "examples": 55, "figures": 50,
        "terms": 55, "exercises": 55, "code": 50, "structure": 55,
        "targets": {
            "sections": (9, 13),
            "points": (3, 4),
            "paragraphs": (3, 5),
            "para_chars": 120,
            "examples_per_section": 1,
            "example_steps": (2, 3),
            "glossary_min": 24,
            "quiz": (4, 6),
            "figs_per_section": 1,
            "fig_cap": 48,
            "cites_per_section": 2,
            "note_chars": (24, 48),
            "eq_min": 2,
            "extras": [],
        },
    },
    "detailed": {
        "depth": 85, "breadth": 90, "examples": 80, "figures": 75,
        "terms": 80, "exercises": 80, "code": 70, "structure": 80,
        "targets": {
            "sections": (10, 14),
            "points": (3, 5),
            "paragraphs": (4, 7),
            "para_chars": 120,
            "examples_per_section": 2,
            "example_steps": (3, 5),
            "glossary_min": 32,
            "quiz": (6, 8),
            "figs_per_section": 2,
            "fig_cap": 60,
            "cites_per_section": 2,
            "note_chars": (30, 60),
            "eq_min": 3,
            "extras": [],
        },
    },
}


def normalize(level: str | None) -> str:
    """认档位名；认不出就按 compact（不猜、不报错——旧数据没有这个字段）。"""
    s = str(level or "").strip().lower()
    return s if s in RANK else DEFAULT


def rank(level: str | None) -> int:
    return RANK[normalize(level)]


def is_upgrade(old: str | None, new: str | None) -> bool:
    """目标档位比现有高，才走「在旧稿上扩写」；同级 = 重做，降级 = 不动。"""
    return rank(new) > rank(old)


def targets(level: str | None = None, weights: dict | None = None) -> dict:
    """取目标值：预设；给了 weights 就按 0-100 在 compact↔detailed 之间插值。"""
    level = normalize(level)
    t = {k: (list(v) if isinstance(v, tuple) else v) for k, v in PRESETS[level]["targets"].items()}
    if not weights:
        return t
    lo, hi = PRESETS["compact"]["targets"], PRESETS["detailed"]["targets"]
    vals = []
    for key, _label, _desc in KNOBS:
        try:
            vals.append(max(0.0, min(100.0, float(weights.get(key, PRESETS[level][key])))) / 100.0)
        except Exception:  # noqa: BLE001
            vals.append(PRESETS[level][key] / 100.0)
    w = sum(vals) / len(vals) if vals else 0.0
    for name in ("sections", "points", "paragraphs", "example_steps", "quiz", "note_chars"):
        a, b = lo[name], hi[name]
        t[name] = tuple(int(round(a[i] + (b[i] - a[i]) * w)) for i in range(2))
    for name in ("examples_per_section", "glossary_min", "figs_per_section", "fig_cap",
                 "cites_per_section", "eq_min"):
        t[name] = int(round(lo[name] + (hi[name] - lo[name]) * w))
    return t


def profile_meta(level: str | None = None, weights: dict | None = None) -> dict:
    """写进 LESSON 的档位记录（不含 targets，避免数据文件随代码变）。"""
    level = normalize(level)
    merged = {k: PRESETS[level][k] for k, _label, _desc in KNOBS}
    if weights:
        for k, _label, _desc in KNOBS:
            try:
                merged[k] = int(max(0, min(100, int(weights.get(k, merged[k])))))
            except Exception:  # noqa: BLE001
                pass
    return {"level": level, "weights": merged}


def _range(pair: tuple) -> str:
    a, b = pair
    return str(a) if a == b else "%d-%d" % (a, b)


def prompt_block(level: str | None = None, lang: str = "zh", weights: dict | None = None) -> str:
    """追加到系统提示词末尾的「补充要求」。compact 返回空串，保持旧提示词不动。"""
    level = normalize(level)
    if level == "compact" and not weights:
        return ""
    t = targets(level, weights)
    nc = t.get("note_chars") or (24, 48)
    zh = (
        "\n详细程度补充要求（覆盖上面同类项里更小的数字，但不许违反硬规则；单段仍 ≤120 字，方便引擎拆段）：\n"
        "· 节数 %s；每节要点 %s 条，段落 %s 段；每段只讲一个意思，段与段之间要有递进。\n"
        "· 每个内容节至少 %d 道 eg；eg 的步骤写 %s 步，步骤要说清「为什么这么做」。\n"
        "· 每个内容节 %s 张原件图（清单够才写）；图注要写「看什么」并带「课件 p.N」。\n"
        "· 术语表至少 %d 条；每条解释 %d-%d 字、写两句（是什么 / 为什么或怎么用）；"
        "带符号的词（如 V_π(s)、Q(s,a)、γ）要把符号写进解释里。\n"
        "· 自测 %s 题，至少 1 道跨节综合题；答案仍以「回看 §<节号>」结尾。\n"
        "· 每节至少 %d 处「课件 p.N」；补充的讲解也不能脱离课件事实。\n"
        "· 课件里有公式 / 更新式 / 价值定义式时，eq 块至少 %d 个：照抄公式，每个 eq 后紧跟一个 table_sym"
        "（符号 / 读法·含义 / 取值）；所有符号收进 appendix.symbols。\n"
        % (_range(t["sections"]), _range(t["points"]), _range(t["paragraphs"]),
           t["examples_per_section"], _range(t["example_steps"]),
           t["figs_per_section"] if t["figs_per_section"] > 1 else "1",
           t["glossary_min"], nc[0], nc[1], _range(t["quiz"]), t["cites_per_section"],
           int(t.get("eq_min") or 0))
    )
    extras = t.get("extras") or []
    if extras:
        zh += "· 额外结构：%s（写成 h3 小标题或独立 p 段，不要只列名词）。\n" % "、".join(extras)
    if level == "detailed":
        zh += ("· 每一节的展开顺序按这一节自己的内容类型定：定义型先给定义再举例；推导型先摆前提再一步步推；"
               "流程型按步骤走；对比型先列表再逐条比；案例型先讲事件再抽结论。\n"
               "· 不许每节都用「是什么 → 为什么 → 怎么用 → 易错点」同一套骨架；段首不要写"
               "「是什么：」「为什么：」「怎么用：」「易错点：」「与前后节的联系：」这类标签；"
               "「易错点」只在真有坑的地方写，整份不超过三分之一节。\n"
               "· 课件只有结论、没有推导时，允许用课件已有的前提补推导，但必须标注「推导」。\n")
    en = (
        "\nDetail-level addendum (overrides smaller numbers above, never violates hard rules; "
        "keep each paragraph <= 60 words so the engine can split):\n"
        "· %s sections; %s key points and %s paragraphs per section, each paragraph one idea.\n"
        "· At least %d eg block(s) per content section; %s steps each, with the reason for each step.\n"
        "· Up to %s source-slide figure(s) per content section (only if the list allows); the caption says "
        "what to look at and keeps 「课件 p.N」.\n"
        "· Glossary at least %d rows; every note is %d-%d characters in two sentences (what it is / why or how); "
        "spell out the symbol (V_π(s), Q(s,a), γ) inside the note when the term has one.\n"
        "· %s quiz items, at least one cross-section question; answers end with 「Review §<no>」.\n"
        "· At least %d 「课件 p.N」 citation(s) per section; added explanation must stay inside the slides' facts.\n"
        "· When the slides carry formulas / update rules / value definitions, use at least %d eq block(s): copy the "
        "formula, then add one table_sym right after it (symbol / reading and meaning / value range); collect all "
        "symbols in appendix.symbols.\n"
        % (_range(t["sections"]), _range(t["points"]), _range(t["paragraphs"]),
           t["examples_per_section"], _range(t["example_steps"]),
           t["figs_per_section"] if t["figs_per_section"] > 1 else "1",
           t["glossary_min"], nc[0], nc[1], _range(t["quiz"]), t["cites_per_section"],
           int(t.get("eq_min") or 0))
    )
    if extras:
        en += "· Extra structure: %s (as h3 subheads or standalone paragraphs, not bare nouns).\n" % ", ".join(extras)
    if level == "detailed":
        en += ("· Choose the order of each section by its own type: definition first then example; derivation from "
               "given premises step by step; procedure by steps; comparison by table then point-by-point; case by "
               "the story then the conclusion. Never force every section through what -> why -> how -> mistakes, "
               "never open a paragraph with those labels, and write common mistakes only where a real trap exists "
               "(at most one third of the sections). When the slides only state a result, derive it from premises "
               "already in the slides and mark it as a derivation.\n")
    return en if str(lang).lower().startswith("en") else zh


def summary_line(level: str | None = None) -> str:
    level = normalize(level)
    return {"compact": "精简（现有口径）",
            "standard": "标准（更多展开与例题）",
            "detailed": "详细（四层展开 + 综合题）"}.get(level, level)
