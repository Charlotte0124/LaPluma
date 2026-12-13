# -*- coding: utf-8 -*-
r"""导入原件 → DeepSeek 写正文 → 落成 <课程>\_lessons\<讲号>.py（英文进 .en.py）。

为什么要有它
    2026-11-18 用户实测：导入 99 页课件后点「开始生成」，出来的是 7 页占位骨架
    （「原件导入占位 · 正文待补」），因为导入只建骨架、不写正文。用户要的是
    「导入 → 开始生成」就能拿到能读的讲义。这个模块补的就是中间这一步。

边界（明写）
    · 只读 <课程>\00_原件 里那一份源 PDF 的文字层；扫描件（没文字层）出不了内容，会明确报错。
    · 源文本超过 MAX_SRC 字符时只取前 MAX_SRC，并在日志里写明（不静默截断）。
    · 模型只负责组织与标注出处；三道门仍照跑，红项不产出。
    · 全英档（lang="en"）专业名称写「English（中文）」：英文在前、中文原名放全角括号里，首次出现写全，
      之后只写英文（用户 2026-11-21「CO2（二氧化碳）而不是直接取代」）。
    · 原件图（用户 2026-11-21「为什么我一点原件的图也看不到」）：课件页导出成 PNG 后列表随提示词下发，
      并要求每节引用；模型漏写时渲染阶段按清单补齐（_build_讲义.ensure_figures），一张都没有时日志写明原因。

用法
    python engine\_draft.py T02 --course DEMO --lang zh
    python engine\_draft.py T02 --course DEMO --lang en
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import paths  # noqa: E402

for _p in (paths.res("api"), paths.res("engine")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import client  # noqa: E402  api\client.py
import _profile  # noqa: E402  详细程度档案（engine/_profile.py）

MAX_SRC = 45000          # 一次送进模型的源文本上限（字符）
MAX_FIGS = 40            # 最多抽多少张课件页图（整页截图）
FALLBACK_FIGS = 12       # 课件没有图片对象时，整页兜底导出最多几张（2026-11-21 加）
# 2026-11-23 用户：「不应该是以图片对于讲解的重要性来选择的吗 而不是先到先得名额吧」
#   名额按「这一页的图值不值」排（_fig_score），先得把「不是内容图」的东西认出来：
FIG_MIN_AREA = 0.01      # 一张图占页面不到 1% → 模板徽标 / 边框 / 水印，不当作内容图
FIG_MIN_PX = 300         # 原图短边不到 300px → 缩略图 / 图标，不当作内容图
FIG_DUP_MAX = 3          # 同一张图出现在 >3 页 → 模板 / 横幅（复制到每页的那种）
# 2026-11-23 用户要求把「图」做得更有信息量：实测图页上最大一张图只占页面 8.7%–41%，
#   整页截图里一多半是页面文字与留白（讲义里等于又贴了一遍正文）。所以导出时裁到图区。
FIG_CROP = True          # 只导出图区（关掉就退回整页截图）
FIG_CROP_PAD = 0.02      # 裁切四周留 2% 页面尺寸的边
FIG_CROP_MIN = 0.12      # 图区占页面 <12% 时不裁（裁了像缩略图，反而看不清）
FIG_CROP_MAX = 0.85      # 图区占页面 ≥85% 基本等于整页，不裁
# 裁切后要多少像素：讲义里图宽度约 17cm，1000px 约合 150dpi（够印）；再高只是把体积抬上去。
FIG_CROP_TARGET_PX = 1000
FIG_CROP_DPI_MAX = 150
FIG_LOW_HEAD = ("目录", "大纲", "致谢", "参考", "参考文献", "复习", "作业", "本章小结",
                "agenda", "outline", "thank", "reference", "revision", "homework", "outcomes")
# 2026-12-09 用户：「如果原课件是这种网格格式 他不会筛选 而直接粘贴上去了」。
#   有些课件是按「讲义拼版」导出的：一页 PDF 并排 2×3 / 2×4 张幻灯片（实测一份 13 页课件：
#   每页 2 列 × 3 行、每格 240.8×180.6pt）。这种页整页贴进讲义就是
#   一面缩略图墙：字看不清，图注也说不清「这一页是什么」。现在按格切成单张幻灯片再导出。
GRID_MIN_CELLS = 4        # 一页里同尺寸、同源图块 ≥4 个才当作拼版页（2×2 起）
GRID_SAME_TOL = 0.03      # 同一组格的宽 / 高相对差上限（拼版页实测完全一致）
GRID_COVER_MIN = 0.45     # 这些格合计占页 ≥45%（实测 2×3 约 52%）；防「4 个图标」误判
GRID_PANEL_PX = 1000      # 单张幻灯片目标宽度像素（讲义里约 17cm 宽 ≈ 150dpi）
GRID_PANEL_DPI_MAX = 300  # 单张幻灯片 dpi 上限（格只有 240pt 宽，150dpi 才 500px，偏糊）
FIG_CACHE_V = 2           # 图清单缓存版本：切图口径一变就 +1，别复用旧口径的 pNNN.png
GLOSSARY_MIN = 20        # 内容门要求的最小术语条数
# 表格（2026-11-23）：get_text 会把表格拍平，有真表时补一段结构化文字
TABLE_MIN_ROWS = 2
TABLE_MIN_COLS = 2
TABLE_MAX_ROWS = 30
ORIG_DIR = "00_原件"

_SYS_ZH = """你是课程讲义编辑。把给定课件（逐页文本，页码已标）整理成一份可打印自学的讲义数据。
硬规则（全部遵守）：
1. 只用课件里真实存在的内容，禁止编造事实、数字、药名；课件没写的就不写。
2. 每节至少一处出处标注，格式严格为「课件 p.N」；每节至少 1 个 q 块，照抄课件原句（不许改写后当引文）。
3. 每节必须有 lec（章节引言，1-2 句，说清这一节讲什么）和 lec_points（2-3 条本节重点，每条带「课件 p.N」或 §节号）。
4. 每个内容节（§0 导读除外）至少一个 eg（例题 / 计算 / 配制步骤）。题面要用课件里的真实数据或公式；
   不要写「怎么安排复习时间」这类与课件无关的通用建议——那不是这一讲的例题。
5. 每节 2-4 段，单段 ≤ 120 字；整节控制在一页内（约 600 字），宁多分节。
6. 术语表至少 20 条，每条带页码，解释写两句 30-60 字：第一句「是什么」，第二句「为什么 / 用在哪」；
   这个词有符号或公式（如 V_π(s)、Q(s,a)、γ、π(a|s)）时，解释里必须写出这个符号，不能只写中文名。
7. 自测 3-6 题，答案末尾必须写「回看 §<节号>」。
8. 只输出 JSON，不要 markdown 代码围栏，不要注释，json.loads 可直接解析。
9. 全中模式：正文中文；术语英文只在术语表给，正文不要自己加英文括号。
10. 节数 8-12 节，no 从 0 连续；summary / glossary / appendix / quiz 的 no 顺延。
11. 输出尽量紧凑，避免超出输出长度。
12. 原件图（用户 2026-11-21「要能看到原件的图」、2026-12-09「网格格式要筛选，不要直接粘贴」）：
    输入末尾给了本讲导出的课件页图清单。每个内容节（§0 导读除外）在正文末尾放 1 个 fig 块：
      · 格式：["fig", "gen/<讲号>/pNNN.png", "这一张画的是什么 + 看图时该看哪里（课件 p.N）"]；
      · 清单里标「p.N 第k张」的，是同一页 PDF 上并排的第 k 张幻灯片（上→下、左→右）：
        要选与本节内容对得上的那一张，不要按清单顺序顺次拿，更不要把整页拼版当一张图；
      · 图注要写「看什么」（例如「看左图虚线路径与 forbidden 格」），不要只复述页面标题；
      · 路径只能原样照抄清单里的，不得改名、加前缀或编造；清单里没有对得上的图就不放 fig。
13. 去模板化（用户 2026-12-09「说话太模板化了」）：
    · 段首不许写「是什么：」「为什么：」「怎么用：」「易错点：」「与前后节的联系：」这类标签；
    · 每节的展开顺序按这一节的内容自己定：定义型先给定义再举例，推导型先摆前提再逐步推，
      流程型按步骤走，对比型先列表再逐条比，案例型先叙述再抽结论；
    · 相邻几节的开头句式不要一个样；「易错点」只在真有坑的地方写，整份别超过三分之一节。
14. 公式与符号（用户 2026-12-09「很多地方的公式和符号没有」）：
    课件出现公式 / 更新式 / 价值定义式时，用 eq 块照抄（下标用 <sub>、上标用 <sup>，不要写 plain 文本），
    紧跟**一个 table_sym 块**逐符号解释（三列：符号 / 读法·含义 / 取值），公式里的每个符号都要有一行；
    所有符号同时收进 appendix.symbols。eq 后面没有 table_sym 的话，内容门会直接判红、成品打不出来。
"""

_SYS_EN = """You are a course handout editor. Turn the given lecture slides (page texts, page numbers marked) into printable self-study handout data.
Hard rules:
1. Use ONLY facts present in the slides. Never invent facts, numbers, or drug names.
2. Every section cites at least one source as "课件 p.N" (keep this exact Chinese marker) and carries at least
   one q block quoting the slide verbatim (never rewrite a quote and present it as verbatim).
3. Every section needs "lec" (chapter overview, 1-2 sentences: what this section teaches) and "lec_points" (2-3 key points, each with a "课件 p.N" or §section anchor).
4. Every content section (except §0) needs at least one "eg" block (worked example / calculation / preparation
   steps) built on the slides' own numbers or formulas — not generic advice such as "how to plan your revision".
5. Each section 2-4 paragraphs, at most 60 words each; keep one section within one printed page (~350 words).
6. Glossary at least 20 rows, each with a page: [中文术语, English term, "课件 p.N", note]. The note is TWO
   sentences of 30-60 characters (what it is / why or where it is used) and spells out the symbol
   (V_π(s), Q(s,a), γ) whenever the term has one. (The engine prints English first and 中文原名 second in
   English handouts — keep the Chinese original in data.)
7. Quiz 3-6 items; every answer ends with "Review §<section no>".
8. Output JSON only, no code fences, no comments; must parse with json.loads.
9. Full-English mode — professional names (用户 2026-11-21「CO2（二氧化碳）而不是直接取代」):
   body text is English, but EVERY professional name / drug name / formula name / compound name / technical term /
   proper name must appear at its 首次 occurrence as English（中文）— English FIRST, the Chinese original inside
   FULL-WIDTH Chinese parentheses（）. After that first occurrence, use the English term alone.
   Good: "CO2（二氧化碳） dissolves in water"; "the Bellman optimality equation（贝尔曼最优方程） holds";
   "Pharmacopoeia（药典） requires it".
   Bad: "CO2 dissolves in water" (Chinese original DROPPED); "二氧化碳 dissolves in water" (English missing);
   "carbon dioxide" alone (Chinese original replaced). Never drop or replace the Chinese original.
10. 8-12 sections, no starting at 0; summary / glossary / appendix / quiz numbers follow.
11. Be compact to fit the output limit.
12. Source-slide figures (important): the input ends with a list of exported slide-page images. When one PDF
    page is a multi-slide handout sheet, each slide is exported separately and labelled 「p.N 第k张」.
    For EVERY content section (except §0) add ONE fig block at the end of its body:
      ["fig", "gen/<no>/p012.png", "what this slide shows + what to look at（课件 p.N）"]
    Pick the slide whose text matches THIS section — not the next row of the list, and never the whole
    multi-slide sheet. Copy the path EXACTLY — never rename it, add a prefix, or invent one. The caption says
    what to look at (e.g. "follow the dashed path to the forbidden cell"), not just the slide title, and keeps
    the "课件 p.N" marker (the engine adds "图 N ·"). If no exported slide matches the section, emit no fig block
    rather than a wrong one. Do not write "see the figure" in prose without a fig block.
13. No template voice (user 2026-12-09 "too templated"): never open a paragraph with a label such as
    what/why/how/common-mistakes/links-to-other-sections. Choose each section's order by its own type
    (definition, derivation, procedure, comparison, case). Vary the opening sentences of neighbouring
    sections, and write "common mistakes" only where a real trap exists (at most one third of the sections).
14. Formulas and symbols (user 2026-12-09 "many formulas and symbols are missing"): when the slides carry a
    formula / update rule / value definition, add an eq block and copy the formula (use <sub> / <sup>, never
    plain text), then add ONE table_sym block right after it explaining every symbol (three columns:
    symbol / reading and meaning / value range). Collect the same symbols in appendix.symbols. An eq block
    without a following table_sym fails the content gate and no PDF is produced.
"""

_SCHEMA = """{
  "zh": "本讲中文标题（英文模式也留中文原名）", "en": "English Title", "sub": "一句话副标题",
  "sections": [
    {"no": "0", "zh": "本讲导读", "en": "Read Me First", "lec": "章节引言（1-2 句）",
     "lec_points": [["本节重点一", "课件 p.5"], ["本节重点二", "§2"]],
     "body": [["p", "段落，标出处（课件 p.5）"], ["q", "课件原句", "课件 p.5"],
              ["ul", ["要点一", "要点二"]], ["eg", "题面", ["步骤1", "步骤2"], "答案"],
              ["eq", "V_π(s) = Σ_a π(a|s) · Q(s,a)，公式原文照抄，次方用 <sup>、下标用 <sub>"],
              ["table_sym", ["符号", "读法·含义", "取值"], [["V<sub>π</sub>(s)", "v pi of s：状态价值", "实数"]]],
              ["note", "提示", "一句提醒"],
              ["table", ["列一", "列二"], [["a", "b"]], ["50%", "50%"]]]}
  ],
  "summary": {"no": "6", "zh": "本讲小结", "en": "Takeaways", "lec": "…",
    "lec_points": [["重点一", "§6"], ["重点二", "§6"]],
    "head": ["要做什么", "要点", "怎么验"], "head_widths": ["26%", "42%", "32%"],
    "rows": [["…", "…", "…"]], "tail": "一句收尾"},
  "glossary": {"no": "7", "zh": "术语表", "en": "Glossary", "lec": "…",
    "rows": [["中文术语", "English", "课件 p.N", "解释（两句：是什么 / 为什么或怎么用，含符号）"]]},
  "appendix": {"no": "8", "zh": "附录", "en": "Appendix", "lec": "…",
    "symbols": [["符号/缩写", "读法·含义", "出处"]], "myths_title": "常见误解", "myths": ["…"]},
  "quiz": {"no": "9", "zh": "自测", "en": "Self-check", "lec": "…",
    "items": [["题目", "答：… 回看 §0"]]}
}"""


def _pylit(v, ind: int = 0) -> str:
    r"""把 dict / list 写成 Python 字面量；全标量列表写成 tuple。

    与 ui\server.py 的 _pylit 同一口径：引擎里 '…%s…' % row 只展开 tuple，
    JSON 的 list 会被当成单个值 → not enough arguments。
    """
    pad = " " * ind
    if isinstance(v, dict):
        if not v:
            return "{}"
        items = []
        for k, x in v.items():
            items.append('%s    %s: %s' % (pad, json.dumps(str(k), ensure_ascii=False), _pylit(x, ind + 4)))
        return "{\n" + ",\n".join(items) + "\n" + pad + "}"
    if isinstance(v, (list, tuple)):
        if not v:
            return "()" if isinstance(v, tuple) else "[]"
        if all(not isinstance(x, (dict, list, tuple)) for x in v):
            body = ", ".join(_pylit(x, 0) for x in v)
            return "(" + body + ("," if len(v) == 1 else "") + ")"
        inner = ",\n".join(pad + "    " + _pylit(x, ind + 4) for x in v)
        return "[\n" + inner + ",\n" + pad + "]"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if v is None:
        return "None"                      # JSON 的 null 不是合法 Python 字面量
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, (int, float)):
        return json.dumps(v)
    return repr(v)


def _read_text(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:  # noqa: BLE001
        return ""


def lesson_path(course: str, no: str, lang: str = "zh") -> str:
    """讲次数据文件：中文 = <no>.py；英文 = <no>.en.py（不覆盖中文）。"""
    suffix = ".en.py" if lang == "en" else ".py"
    return paths.data_or_res(course, "_lessons", no + suffix)


def fig_overrides(course: str, no: str) -> tuple:
    r"""读 <课程>\_lessons\<讲号>.py 里手写的 FIG_PAGES / FIG_SKIP（按页号指定，优先于自动排序）。

    2026-11-23：自动排序只认版面与文字，认不出「这一页是本节的关键图」这种语义；
    所以留一个手闸——你在讲次数据文件里加一行就能一票指定（不用改代码）：
        FIG_PAGES = [12, 13, 27]   # 这几页的图必须进讲义
        FIG_SKIP  = [1, 48]        # 这几页不要（封面/致谢/重复图）
    """
    text = _read_text(lesson_path(course, no, "zh"))
    def nums(key):
        m = re.search(key + r"\s*=\s*\[([0-9,\s]*)\]", text)
        if not m:
            return ()
        return tuple(int(x) for x in re.findall(r"\d+", m.group(1)))
    return nums("FIG_PAGES"), nums("FIG_SKIP")


def source_of(course: str, no: str) -> tuple[str, str]:
    """找到这一讲对应的原件 PDF：先认 stub-from 标记，再按标题在 00_原件 里找。"""
    p = lesson_path(course, no, "zh")
    text = _read_text(p)
    m = re.search(r"stub-from:\s*" + re.escape(ORIG_DIR) + r"/([^\"'\n]+)", text)
    name = (m.group(1).strip() if m else "")
    odir = paths.data(course, ORIG_DIR)
    if not os.path.isdir(odir):
        odir = paths.res(course, ORIG_DIR)
    if name:
        full = os.path.join(odir, name)
        if os.path.isfile(full):
            return full, name
    # 二次导入 / 已生成过的讲次：从 meta 的「源课件」行取
    m3 = re.search(r'"源课件"\s*,\s*"([^"]+)"', text) or re.search(r"\('源课件',\s*'([^']+)'\)", text)
    if m3:
        nm = m3.group(1).split("/")[-1]
        full = os.path.join(odir, nm)
        if os.path.isfile(full):
            return full, nm
    if os.path.isdir(odir):
        pdfs = [x for x in os.listdir(odir) if x.lower().endswith(".pdf")]
        if len(pdfs) == 1:                       # 这门课只有一份原件：就用它
            return os.path.join(odir, pdfs[0]), pdfs[0]
    m2 = re.search(r'"zh":\s*"([^"]+)"', text)
    if m2 and os.path.isdir(odir):
        for fn in os.listdir(odir):
            if fn.lower().endswith(".pdf") and os.path.splitext(fn)[0] == m2.group(1):
                return os.path.join(odir, fn), fn
    raise FileNotFoundError("找不到这一讲的原件：%s\\%s（先导入课件）" % (course, ORIG_DIR))


def _table_text(page) -> str:
    """把这一页里的表格补成「行1: a | b | c」的结构化文字（2026-11-23）。

    为什么：get_text("text") 把表格拍成一行行文字，列的对应关系全丢——模型看到的是
    「AaBbCc」这种串，写进讲义就错位。实测真实课件里表格不多（11 份里 3 份有，共 6 张），
    所以这里只做「有真表就补一段」，没有表格的页一个字都不加。
    """
    try:
        tabs = page.find_tables()
        rows = []
        for t in tabs.tables:
            try:
                data = t.extract()
            except Exception:  # noqa: BLE001
                continue
            data = [r for r in (data or []) if r]
            if len(data) < TABLE_MIN_ROWS:
                continue
            if max(len(r) for r in data) < TABLE_MIN_COLS:
                continue
            for r in data[:TABLE_MAX_ROWS]:
                cells = [re.sub(r"\s+", " ", str(c or "")).strip() for c in r]
                rows.append(" | ".join(cells))
        return ("\n【表格】\n" + "\n".join(rows)) if rows else ""
    except Exception:  # noqa: BLE001
        return ""


def _grid_panels(page, infos: list) -> list:
    """讲义拼版页 → [(格号, (x0, y0, x1, y1)), …]，按「上→下、左→右」编号；不是拼版返回 []。

    认法（只有版面事实，不猜语义）：
      · 同一 xref 的图块在一页里出现 ≥4 次（拼版页的每格底图是同一张）；
      · 这些块宽高一致（相对差 ≤3%）、排成 ≥2 列 × ≥2 行；
      · 合计占页 ≥45%（4 个图标凑不出这个面积）。
    缺格也认：底图可能少画一格（实测第 13 页只有 5 块、但网格仍是 2×3），
    所以按列 × 行还原全部格子，空格的文字为空、导出时跳过。
    """
    try:
        groups = {}
        for im in infos or ():
            xref = im.get("xref")
            bb = im.get("bbox") or None
            if not xref or not bb:
                continue
            groups.setdefault(int(xref), []).append((float(bb[0]), float(bb[1]),
                                                     float(bb[2]), float(bb[3])))
        if not groups:
            return []
        r = page.rect
        parea = (r.width * r.height) or 1.0
        best = None
        for xref, bbs in groups.items():
            if len(bbs) < GRID_MIN_CELLS:
                continue
            ws = [b[2] - b[0] for b in bbs]
            hs = [b[3] - b[1] for b in bbs]
            if max(ws) <= 1 or max(hs) <= 1:
                continue
            if (max(ws) - min(ws)) > GRID_SAME_TOL * max(ws):
                continue
            if (max(hs) - min(hs)) > GRID_SAME_TOL * max(hs):
                continue
            _cover = sum(w * h for w, h in zip(ws, hs)) / parea
            if _cover <= 0:
                continue
            if best is None or len(bbs) > len(best):
                best = bbs
        if not best:
            return []
        bbs = best
        w = sum(b[2] - b[0] for b in bbs) / len(bbs)
        h = sum(b[3] - b[1] for b in bbs) / len(bbs)

        def _cl(vals, tol):
            out = []
            for v in sorted(vals):
                if out and abs(v - out[-1][-1]) <= tol:
                    out[-1].append(v)
                else:
                    out.append([v])
            return [sum(g) / len(g) for g in out]

        xs = _cl([b[0] for b in bbs], max(2.0, r.width * 0.02))
        ys = _cl([b[1] for b in bbs], max(2.0, r.height * 0.02))
        if len(xs) < 2 or len(ys) < 2 or len(xs) * len(ys) < GRID_MIN_CELLS:
            return []
        # 占页比按「还原出来的整张网格」算，不按实有块：拼版页可能少画一格（实测第 13 页 5/6），
        #   但网格本身仍是 2×3；4 个图标凑成的 2×2 只有 40% 上下，仍会被挡在外面。
        grid_cover = len(xs) * len(ys) * w * h / parea
        if grid_cover < GRID_COVER_MIN:
            return []
        if len(xs) * len(ys) > len(bbs) + 2:       # 还原出的格子比实有块多太多 → 不是拼版
            return []
        out, k = [], 0
        for y in ys:
            for x in xs:
                k += 1
                if x + w > r.x1 + 1 or y + h > r.y1 + 1:
                    continue
                out.append((k, (x, y, x + w, y + h)))
        return out
    except Exception:  # noqa: BLE001
        return []


def _panel_text(page, rect) -> str:
    """一整格幻灯片自己的文字（按格裁出来读，不是整页）。"""
    try:
        import pymupdf
        t = page.get_text("text", clip=pymupdf.Rect(*rect)) or ""
    except Exception:  # noqa: BLE001
        return ""
    return "\n".join(x.strip() for x in t.splitlines() if x.strip())


def page_blocks(pdf: str) -> tuple[list, int, int]:
    """PDF → 每页一块「【课件 p.N】+ 文字（有表格就附结构化表格）」。

    返回 (blocks, 有内容的页数, 总页数)。扫描件得到 0 块。draft() 用它来分块生成。
    """
    try:
        import pymupdf
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("缺 pymupdf，读不了 PDF：%r" % (e,))
    doc = pymupdf.open(pdf)
    blocks, n = [], 0
    total = len(doc)
    for i, pg in enumerate(doc, 1):
        # 2026-12-09：拼版页按格给文字，模型才知道「p.2 的第 4 张写了什么」，
        #   才有机会把「该看哪一张」对上（原来 6 张幻灯片的文字糊成一段）。
        try:
            infos = pg.get_image_info(xrefs=True) or []
        except Exception:  # noqa: BLE001
            infos = []
        panels = _grid_panels(pg, infos)
        if panels:
            parts = []
            for k, rect in panels:
                pt = _panel_text(pg, rect)
                if pt:
                    parts.append("[第%d张]\n%s" % (k, pt))
            if parts:
                tab = _table_text(pg)
                blocks.append("【课件 p.%d】\n本页是讲义拼版（%d 张幻灯片，按上→下、左→右编号）：\n%s%s"
                              % (i, len(panels), "\n".join(parts), (("\n" + tab) if tab else "")))
                n += 1
                continue
        t = (pg.get_text("text") or "").strip()
        tab = _table_text(pg)
        if not t and not tab:
            continue
        t = "\n".join(x.strip() for x in t.splitlines() if x.strip())
        body = t + (("\n" + tab) if tab else "")
        blocks.append("【课件 p.%d】\n%s" % (i, body))
        n += 1
    doc.close()
    return blocks, n, total


def pages_text(pdf: str, emit=print) -> tuple[str, int, int]:
    """PDF 文字层 → (带页码的文本, 有文字的页数, 总页数)。扫描件会得到 0 页。"""
    blocks, n, total = page_blocks(pdf)
    text = "\n\n".join(blocks)
    if not text:
        raise RuntimeError("这份 PDF 没有文字层（像是扫描件）：%s" % os.path.basename(pdf))
    if len(text) > MAX_SRC:
        emit("[注意] 源文本 %d 字符，超过上限 %d：draft() 会分块生成（这一份不再被截断）"
             % (len(text), MAX_SRC))
    return text, n, total


def _save_page_png(page, out_root: str, i: int, clip=None) -> str | None:
    """把一页课件导出成 PNG；clip 给了就只导出那块区域。

    2026-11-23（用户要求提高「信息量」）：以前一律整页 96 dpi，而实测图页上最大的图只占
    8.7%–41%，整页截图一多半是页面文字与留白——讲义里那张「原件图」等于又贴了一遍正文。
    现在按图区裁切，并按比例提 dpi（裁到 30% 宽就按 ~300 dpi 出图），保证贴进讲义时
    像素量不低于整页截图，不会变糊；整页那条路原样保留。
    """
    try:
        import pymupdf
        name = "p%03d.png" % i
        dst = os.path.join(out_root, name)
        if clip is None or not FIG_CROP:
            page.get_pixmap(dpi=96).save(dst)
            return name
        w_pt = max(1.0, clip[2] - clip[0])
        dpi = int(min(FIG_CROP_DPI_MAX, max(96, round(FIG_CROP_TARGET_PX * 72.0 / w_pt))))
        page.get_pixmap(dpi=dpi, clip=pymupdf.Rect(*clip)).save(dst)
        return name
    except Exception:  # noqa: BLE001
        return None


def _save_panel_png(page, out_root: str, i: int, k: int, rect) -> str | None:
    """拼版页里的第 k 张幻灯片 → pNNN_k.png（2026-12-09）。

    文件名里保留页码 pNNN：图注、引用跳转、「只给页码」的修正都靠它，不因切格而变。
    """
    try:
        import pymupdf
        name = "p%03d_%d.png" % (i, k)
        dst = os.path.join(out_root, name)
        w_pt = max(1.0, rect[2] - rect[0])
        dpi = int(min(GRID_PANEL_DPI_MAX, max(96, round(GRID_PANEL_PX * 72.0 / w_pt))))
        page.get_pixmap(dpi=dpi, clip=pymupdf.Rect(*rect)).save(dst)
        return name
    except Exception:  # noqa: BLE001
        return None


def _page_head(page) -> str:
    """这一页的开头一行（用来认「目录 / 致谢 / 复习」这类页）。"""
    try:
        t = (page.get_text("text") or "").strip()
    except Exception:  # noqa: BLE001
        return ""
    return t.split("\n")[0][:60] if t else ""


def _fig_score(chars: int, real: float, big: float, head: str) -> float:
    """这一页的图「值不值占一个名额」的分数——只量版面与文字，不猜语义。

    2026-11-23 用户：「不应该是以图片对于讲解的重要性来选择的吗 而不是先到先得名额吧」，
    选了「按版面启发式排」。于是规则明写成三条，可复算、可复盘：
      · 真图占页比（去掉模板徽标 / 缩略图 / 重复图之后）：占半页的示意图 >> 角落小图；
      · 这一页的字数：字越少，图越像这一页的主角；
      · 页首文本：目录 / 大纲 / 致谢 / 参考 / 复习 / 作业 这类页降权。
    """
    s = 3.0 * min(big, 1.0) + 1.2 * min(real, 1.0)
    if chars < 120:
        s += 0.6
    elif chars < 300:
        s += 0.2
    low = (head or "").strip().lower()
    if any(k in low for k in FIG_LOW_HEAD):
        s -= 1.5
    return round(s, 3)


def _crop_rect(page, imgs: list, dup: dict) -> tuple | None:
    """这一页要导出的区域：真图的并集 + 2% 留白；太小 / 接近整页时返回 None（用整页）。

    2026-11-23：图区占页 <12% 时裁出来只有一小块，贴进讲义反而是缩略图（看不清），
    所以那种页仍然整页导出；≥85% 时裁不裁差别不大，也不裁。
    """
    keep = [im for im in imgs
            if im[0] >= FIG_MIN_AREA and im[1] >= FIG_MIN_PX
            and dup.get(im[2], 1) <= FIG_DUP_MAX and len(im) > 3]
    if not keep:
        return None
    r = page.rect
    pad_x, pad_y = r.width * FIG_CROP_PAD, r.height * FIG_CROP_PAD
    x0 = max(r.x0, min(im[3][0] for im in keep) - pad_x)
    y0 = max(r.y0, min(im[3][1] for im in keep) - pad_y)
    x1 = min(r.x1, max(im[3][2] for im in keep) + pad_x)
    y1 = min(r.y1, max(im[3][3] for im in keep) + pad_y)
    if x1 - x0 <= 1 or y1 - y0 <= 1:
        return None
    frac = ((x1 - x0) * (y1 - y0)) / ((r.width * r.height) or 1)
    if frac < FIG_CROP_MIN or frac >= FIG_CROP_MAX:
        return None
    return (x0, y0, x1, y1)


def _real_area(imgs: list, dup: dict) -> tuple:
    """一页里「真图」的合计占比与最大一张占比。

    2026-11-23：课件几乎每页都带同一个模板徽标（实测一份 57 页课件里，同一张图重复 57 页、
    每页只占 0.3%）。这种页整页截进讲义只是「一张文字页的照片」，不增加信息，所以不算真图；
    但它不影响这一讲照常生成正文，只是不占图的名额。
    """
    keep = [im for im in imgs
            if im[0] >= FIG_MIN_AREA and im[1] >= FIG_MIN_PX
            and dup.get(im[2], 1) <= FIG_DUP_MAX]
    if not keep:
        return 0.0, 0.0
    return round(sum(min(im[0], 1.0) for im in keep), 3), round(max(im[0] for im in keep), 3)


def real_figure_pages(pdf: str) -> set:
    """这份课件里「真有内容图」的页（与 extract_figures 同一判据：占页 ≥1%、短边 ≥300px、同图不重复 >3 页）。

    2026-11-22 用户：「90% 都要是原课件的图，也要防伪图」——补图 / 修图名之前先用它过一遍：
    页上只有模板徽标、或者干脆是纯文字页的「页图」，看着像图，其实什么也没画出来。
    读不到就返回空集合（调用方当作「不知道」，不拦，别把好图误杀）。"""
    try:
        import pymupdf
    except Exception:  # noqa: BLE001
        return set()
    out = set()
    try:
        dup = {}
        per = {}
        with pymupdf.open(pdf) as doc:
            for i, page in enumerate(doc, 1):
                try:
                    infos = page.get_image_info(xrefs=True)
                except Exception:  # noqa: BLE001
                    continue
                if _grid_panels(page, infos):
                    out.add(i)             # 拼版页：每一格都是一张真幻灯片，别当成「纯文字页」剔掉
                    continue
                r = page.rect
                parea = (r.width * r.height) or 1.0
                imgs = []
                for im in infos:
                    bb = im.get("bbox") or (0, 0, 0, 0)
                    area = max(0.0, bb[2] - bb[0]) * max(0.0, bb[3] - bb[1]) / parea
                    px = max(int(im.get("width") or 0), int(im.get("height") or 0))
                    try:
                        h = hashlib.md5(doc.extract_image(im["xref"])["image"]).hexdigest()[:10]
                    except Exception:  # noqa: BLE001
                        h = "?"
                    imgs.append((area, px, h, (bb[0], bb[1], bb[2], bb[3])))
                    if area >= FIG_MIN_AREA and px >= FIG_MIN_PX:
                        dup[h] = dup.get(h, 0) + 1
                per[i] = imgs
        for i, imgs in per.items():
            real, _big = _real_area(imgs, dup)
            if real > 0:
                out.add(i)
    except Exception:  # noqa: BLE001
        return set()
    return out


class FigList(list):
    """[(相对路径, 页码), …] + 每张「这一张写了什么」的短提示（hints，只给提示词用）。

    为什么是 list 的子类：调用方（draft / 判据 / 缓存）一直在按二元组解包，
    换字典会牵一片；子类既能保持 [] 的用法，又能带上不参与排序的提示。
    """

    def __init__(self, items=(), hints: dict | None = None):
        super().__init__(items)
        self.hints = dict(hints or {})


def _save_fig_manifest(path: str, key: dict | None, figs: list) -> None:
    """记下「这份课件导出了哪些图」，下次同一份课件可直接复用（写失败不影响生成）。"""
    if not key:
        return
    try:
        with open(path, "w", encoding="utf-8") as f:
            hints = getattr(figs, "hints", {}) or {}
            json.dump({"key": key, "figs": [[a, int(b)] for a, b in figs], "hints": hints},
                      f, ensure_ascii=False)
    except Exception:  # noqa: BLE001
        pass


def extract_figures(pdf: str, course: str, no: str, emit=print,
                    fig_pages=(), fig_skip=(), cap: int = MAX_FIGS) -> list:
    """把课件页导出成整页 PNG，供模型用 fig 块引用。

    2026-11-19 用户：「生成的东西少了引用课件 PDF 原文截图图片」——讲义要以课件为依据，
    不是只把文字复述一遍。导出有图片对象的页，最多 MAX_FIGS 张，96 dpi。
    2026-11-21 用户：「为什么我一点原件的图也看不到」——两条修：
      · 纯文字 / 矢量版式的课件（没有图片对象）不再「抽 0 张、一声不响」：改为整页导出，
        让读者至少能看到原件版式（日志写明这是兜底，最多 FALLBACK_FIGS 张）；
      · 导出前清掉上一次的 pNNN.png，换课件重导不会把旧图混进新讲义。
    2026-11-23 用户：「不应该是以图片对于讲解的重要性来选择的吗 而不是先到先得名额吧」：
      以前是**按页序抓前 40 张**，名额被「只挂模板徽标的纯文字页」占掉、真图被砍（实测一份
      57 页课件：前 40 页里 10 页是徽标页，第 41–55 页的真图全丢）。现在按 _fig_score 从高到低
      取，页序只在同分时定先后；被丢掉的页在日志里点名 + 给分，可复盘。
      个人指定：FIG_PAGES / FIG_SKIP（写在 <课程>\\_lessons\\<讲号>.py 里，优先于自动排序）。
    返回 [(相对 <课程>\\\\06_笔记\\\\assets 的路径, 页码), …]；返回空列表时日志一定说明原因。
    """
    try:
        import pymupdf
    except Exception:  # noqa: BLE001
        emit("[图] 缺 pymupdf，抽不了课件页图；这一讲不会有原件图")
        return []
    out_root = paths.data(course, "06_笔记", "assets", "gen", no)
    try:
        os.makedirs(out_root, exist_ok=True)
    except Exception as e:  # noqa: BLE001
        emit("[图] 建目录失败（%r），抽不了课件页图；这一讲不会有原件图：%s" % (e, out_root))
        return []
    # 2026-12-06：同一份课件、同一组 FIG_PAGES/FIG_SKIP、同样够用的名额 → 直接复用上次导出。
    #   升级详细版会再走一次 draft()，图没变就不该重导几十张 PNG（省时间，也省重新裁图的误差）。
    man = os.path.join(out_root, "_figs.json")
    cache_key = None
    try:
        st = os.stat(pdf)
        cache_key = {"v": FIG_CACHE_V, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                     "pages": [int(x) for x in fig_pages], "skip": [int(x) for x in fig_skip]}
        cached = json.load(open(man, encoding="utf-8"))
        if cached.get("key") == cache_key:
            assets = paths.data(course, "06_笔记", "assets")
            figs = [(x[0], int(x[1])) for x in (cached.get("figs") or [])
                    if os.path.isfile(os.path.join(assets, *str(x[0]).split("/")))]
            if figs:
                n = max(1, int(cap))
                emit("[图] 复用上次导出的 %d 张课件页图（课件没变，不重导；名额 %d）"
                     % (min(len(figs), n), n))
                return FigList(figs[:n], cached.get("hints") or {})
    except Exception:  # noqa: BLE001
        pass
    # 清掉上一轮导出的页图：换课件重导时旧图会混进清单（gen/ 是生成物，删了可重导）
    stale = 0
    for fn in os.listdir(out_root):
        if re.match(r"^p\d{3}(_\d+)?\.(png|jpg|jpeg|webp)$", fn, re.I):
            try:
                os.remove(os.path.join(out_root, fn))
                stale += 1
            except Exception:  # noqa: BLE001
                pass
    if stale:
        emit("[图] 清掉上次导出的 %d 张旧页图（换课件重导不带旧图）" % stale)

    out, failed = [], []
    total = 0
    try:
        with pymupdf.open(pdf) as doc:
            total = len(doc)
            cands, dup, imgs_of, panels_of = [], {}, {}, {}
            for i, page in enumerate(doc, 1):
                try:
                    infos = page.get_image_info(xrefs=True)
                except Exception:  # noqa: BLE001
                    continue
                if not infos:
                    continue
                r = page.rect
                parea = (r.width * r.height) or 1.0
                imgs = []
                for im in infos:
                    bb = im.get("bbox") or (0, 0, 0, 0)
                    area = max(0.0, bb[2] - bb[0]) * max(0.0, bb[3] - bb[1]) / parea
                    px = max(int(im.get("width") or 0), int(im.get("height") or 0))
                    try:
                        h = hashlib.md5(doc.extract_image(im["xref"])["image"]).hexdigest()[:10]
                    except Exception:  # noqa: BLE001
                        h = "?"
                    imgs.append((area, px, h, (bb[0], bb[1], bb[2], bb[3])))
                    if area >= FIG_MIN_AREA and px >= FIG_MIN_PX:
                        dup[h] = dup.get(h, 0) + 1
                imgs_of[i] = imgs
                panels = _grid_panels(page, infos)
                if panels:
                    panels_of[i] = panels
                cands.append((i, len((page.get_text("text") or "").strip()), _page_head(page), imgs))

            scored = []
            panel_cells = {}           # 页号 → [(格号, Rect, 这一格的文字)]，导出与提示都靠它
            for i, chars, head, imgs in cands:
                if i in panels_of:
                    # 拼版页：名额按「页」算，但图按「张」出。这一页有没有值得看的幻灯片，
                    # 用量完之后各格最高分来判断；纯文字幻灯片保底 1.0（它本身就是原件的一页）。
                    pr = doc[i - 1].rect
                    page_area = (pr.width * pr.height) or 1.0
                    cells, best = [], 0.0
                    for k, rect in panels_of[i]:
                        t = _panel_text(doc[i - 1], rect)
                        if not t:
                            continue        # 空白幻灯片（页面上什么都没写）
                        cells.append((k, rect, t))
                        cell_area = max(1.0, (rect[2] - rect[0]) * (rect[3] - rect[1]))
                        pf = page_area / cell_area
                        pins = [(im[0] * pf, im[1], im[2], im[3]) for im in imgs
                                if rect[0] <= (im[3][0] + im[3][2]) / 2 <= rect[2]
                                and rect[1] <= (im[3][1] + im[3][3]) / 2 <= rect[3]]
                        preal, pbig = _real_area(pins, dup)
                        best = max(best, _fig_score(len(t), preal, pbig, t.split("\n")[0][:60]))
                    if cells:
                        panel_cells[i] = cells
                        scored.append((i, round(max(1.0, best), 3)))
                        continue
                    # 认出网格但每一格都没有文字（例如一页四个大图标）：退回整页口径，别把这一页丢掉
                real, big = _real_area(imgs, dup)
                if real <= 0:
                    continue            # 只有模板徽标 / 缩略图：这页不给名额（正文照旧生成）
                scored.append((i, _fig_score(chars, real, big, head)))
            scored.sort(key=lambda x: (-x[1], x[0]))
            score_of = dict(scored)

            forced = sorted({int(p) for p in fig_pages if 1 <= int(p) <= total})
            skipped = {int(p) for p in fig_skip if 1 <= int(p) <= total}
            if not scored and not forced:
                # 一页真图都没有（纯文字 / 矢量版式）：整页兜底导出，别静默给一份没图的讲义
                capn = min(cap, FALLBACK_FIGS)
                for i, page in enumerate(doc, 1):
                    if len(out) >= capn:
                        break
                    if not (page.get_text("text") or "").strip():
                        continue        # 空白页不导
                    name = _save_page_png(page, out_root, i)
                    if name:
                        out.append(("gen/%s/%s" % (no, name), i))
                    if len(out) >= capn:
                        break
                if out:
                    emit("[图] 这份课件 %d 页都没有内容图（纯文字/矢量版式）：改为整页导出 %d 页，"
                         "让讲义能看到原件版式 → %s" % (total, len(out), out_root))
                else:
                    emit("[图] 这份课件导不出页图（%d 页既没有图片对象、也没有文字层，像是扫描件）"
                         "→ 这一讲不会有原件图" % total)
                # 注意：这里必须把整页兜底导出的清单返回出去（HEAD 版本就是这样）。
                #   2026-11-23 我重写这个函数时只写了 return []，结果纯文字课件「导了 6 页却说
                #   没有可用页图」，提示词里一张图都没有——由 check-draft-chunks 第 1 项抓出来。
                _save_fig_manifest(man, cache_key, FigList(out))
                return FigList(out)

            keep = [p for p in forced if p not in skipped][:cap]
            for i, _s in scored:
                if len(keep) >= cap:
                    break
                if i in skipped or i in keep:
                    continue
                keep.append(i)
            keep = sorted(set(keep))[:cap]
            if not keep:
                emit("[图] 一页可用的课件图都没有（真图全被 FIG_SKIP 排除，或都是模板徽标）→ 这一讲不带原件图")
            hints, panel_n = {}, 0
            for i in keep:
                page = doc[i - 1]
                cells = panel_cells.get(i)
                if cells:
                    # 拼版页：一格一张幻灯片，整页不再贴（用户 2026-12-09「不会筛选就直接粘贴上去」）
                    for k, rect, t in cells:
                        if len(out) >= cap:
                            break
                        name = _save_panel_png(page, out_root, i, k, rect)
                        if not name:
                            failed.append(i)
                            continue
                        rel = "gen/%s/%s" % (no, name)
                        out.append((rel, i))
                        hints[rel] = re.sub(r"\s+", " ", t.split("\n")[0]).strip()[:40]
                        panel_n += 1
                    continue
                name = _save_page_png(page, out_root, i, _crop_rect(page, imgs_of.get(i, []), dup))
                if name:
                    out.append(("gen/%s/%s" % (no, name), i))
                else:
                    failed.append(i)
    except Exception as e:  # noqa: BLE001
        emit("[图] 抽图失败（%r）；这一讲不会有原件图" % (e,))
        return []

    if out:
        emit("[图] 课件共 %d 页：%d 页有图片对象 → 其中 %d 页有可用图 → 按重要性取 %d 张%s → %s"
             % (total, len(cands), len(scored), len(out),
                "（另有 %d 页导出失败：%s）" % (len(failed), "、".join("p.%d" % p for p in failed[:5]))
                if failed else "", out_root))
    if panel_n:
        emit("[图] 其中 %d 张来自「讲义拼版页」：按格切成单张幻灯片（pNNN_k.png），不再整页贴拼版"
             % panel_n)
    dropped = [(i, score_of.get(i)) for i, _s in scored if i not in set(keep) and i not in skipped]
    if dropped:
        head = "、".join("p.%d(分 %.1f)" % (i, s) for i, s in dropped[:8])
        lost_cells = sum(len(panel_cells.get(i) or []) for i, _s in dropped)
        emit("[图] 名额 %d 张不够：另有 %d 页%s没进讲义 —— %s%s（要指定就写 FIG_PAGES / FIG_SKIP）"
             % (cap, len(dropped),
                "（共 %d 张幻灯片）" % lost_cells if lost_cells else "真图",
                head, " 等" if len(dropped) > 8 else ""))
    if forced or skipped:
        emit("[图] 手写指定覆盖：FIG_PAGES=%r FIG_SKIP=%r" % (list(forced), sorted(skipped)))
    _save_fig_manifest(man, cache_key, FigList(out, hints))
    return FigList(out, hints)


def _fig_help(figs: list, lang: str, per_section: int = 1) -> str:
    """把图清单 + 用法说明紧贴在用户输入末尾：模型最容易照着最近的格式写。

    2026-11-21：只在 system 里写一条「有图就引用」时，模型经常只写文字描述、不写 fig 块；
    把清单和「每节几张、路径原样照抄」贴到源文本后面，比远在 system 里的规矩更容易被照做。
    2026-12-06：张数跟着详细程度走（精简 1 张 / 详细 2 张），不再写死 1。
    """
    if not figs:
        return ""
    n = max(1, int(per_section or 1))
    hints = getattr(figs, "hints", {}) or {}

    def _row(rel, pg):
        m = re.search(r"p\d{3}_(\d+)\.png$", rel)
        tag = ("p.%d 第%s张" % (pg, m.group(1))) if m else ("p.%d" % pg)
        h = (hints.get(rel) or "").strip()
        return "%s → %s%s" % (tag, rel, ("　｜这一张是：" + h) if h else "")

    rows = "\n".join(_row(rel, pg) for rel, pg in figs)
    if lang == "en":
        return ("\n\nExported source-slide images for this lecture (use fig blocks; copy the path EXACTLY, "
                "do not rename it or add a prefix). When one page is a multi-slide handout sheet, each slide is "
                "exported separately and labelled 「p.N 第k张」= slide k on page N:\n" + rows +
                "\n\nFor EVERY content section (except §0) add up to %d fig block(s) at the end of body:\n" % n +
                '["fig", "<exact path from the list above>", "what this slide shows + what to look at（课件 p.N）"]\n'
                "Pick the slide whose text matches THIS section — not the first row of the list, and never a whole "
                "multi-slide sheet. If no exported slide matches the section, add no fig block instead of a wrong one.\n"
                "Never just write \"see the figure\" in prose without a fig block.")
    return ("\n\n本讲导出的课件页图（fig 块只能引用这些路径，原样照抄，不要改名或加前缀）。\n"
            "如果一页是「讲义拼版」（一页并排好几张幻灯片），这里已按张切开，标「p.N 第k张」＝第 N 页上的第 k 张"
            "（上→下、左→右编号）：\n" + rows +
            "\n\n每个内容节（§0 导读除外）在正文末尾放 %d 个 fig 块：\n" % n +
            '["fig", "<上面清单里的原路径>", "这一张画的是什么 + 看图时该看哪里（课件 p.N）"]\n'
            "取图规矩：选「那张的内容与本节讲的东西对得上」的一张，不要按清单顺序顺次拿，也不要拿整页拼版；"
            "同一页有六张时，六张是六张不同的幻灯片，图注要写这一张的标题与看点。\n"
            "清单只列到上面最后一行；清单里没有的页 / 第 k 张就是没导出，不要写它们的 fig 块。\n"
            "清单里没有与本节对得上的图，就不放 fig 块——宁可少一张，也不要放一张对不上的。\n"
            "不要只在正文里写「见图」而不用 fig 块。")


def _strip_fence(txt: str) -> str:
    txt = (txt or "").strip()
    fence = chr(96) * 3
    if txt.startswith(fence):
        txt = txt.split("\n", 1)[1] if "\n" in txt else ""
    txt = txt.replace(fence + "json", "").replace(fence, "").strip()
    return txt


def _loads_exact(txt: str):
    """整段能当 JSON 读才算数；读不出返回 None。"""
    body = (txt or "").strip()
    if not body:
        return None
    try:
        return json.loads(body, strict=False)
    except Exception:  # noqa: BLE001
        return None


def _scan_any(txt: str):
    """模型偶尔把示例 JSON 和真正的 JSON 一起吐出来，或正文后面又跟一段。

    从每个 { / [ 起试 raw_decode：优先取「像 LESSON」（带 sections）的那个，
    否则取第一个能解开的。
    """
    dec = json.JSONDecoder(strict=False)
    first_any = None
    for m in re.finditer(r"[\[{]", txt or ""):
        try:
            obj, _end = dec.raw_decode((txt or "")[m.start():])
        except Exception:  # noqa: BLE001
            continue
        if isinstance(obj, dict) and "sections" in obj:
            return obj
        if first_any is None:
            first_any = obj
    return first_any


def _json_of(txt: str) -> dict:
    """从模型输出里取 JSON。

    2026-11-21 用户点「开始生成」拿到「[停] 补正文失败：JSONDecodeError('Expecting property
    name enclosed in double quotes: line 1 column 1126')」——模型这次没按约定只吐一个对象。
    以前是「第一个 { 到最后一个 }」一刀切：多吐一个对象、或前面带示例，就必错。
    现在分两轮：先要求整段可解析（原样 / 去掉尾逗号），都不行再从括号起点逐个扫描。
    """
    body = _strip_fence(txt)
    cands = [body]
    fixed = re.sub(r",\s*([}\]])", r"\1", body)
    if fixed != body:
        cands.append(fixed)
    for cand in cands:
        obj = _loads_exact(cand)
        if obj is not None:
            return obj
    for cand in cands:
        obj = _scan_any(cand)
        if obj is not None:
            return obj
    raise ValueError("模型输出不是合法 JSON（%d 字符）" % len(body or ""))


# 2026-12-09 用户：「说话太模板化了……全部都是 是什么： 为什么需要： 怎么用： 易错点： 与前后节的联系」。
#   实测一份 12 节的讲义里，「是什么：」开头 11 段、「易错点：」11 段、「怎么用：」9 段——提示词劝不住。
#   这一条是确定性的兜底：只认这张固定表里的标签，把「是什么：X」削成「X」（中文削掉标签仍然通顺），
#   不碰「注意：」「结论：」「前提：」这类真内容。
_TEMPLATE_LABEL = re.compile(
    r"^\s*(?:<(?:b|em|strong)>\s*)?"
    r"(?:是什么|什么是|为什么需要|为什么用它|为什么重要|为什么|怎么用|怎么做|"
    r"易错点|容易错在哪|与前后节的联系|与前后节联系|前后节的联系|前后联系|"
    r"概念展开|关键细节)\s*[：:]\s*(?:</(?:b|em|strong)>\s*)?")


def _detemplate_text(s: str) -> str:
    """去掉段首的「是什么：」这类模板标签；削不出内容就原样返回（不删段落）。"""
    t = str(s or "")
    for _ in range(3):          # 「<b>是什么：</b>」这种套标签的可能要削两轮
        t2 = _TEMPLATE_LABEL.sub("", t, count=1)
        if t2 == t:
            break
        t = t2.strip()
    return t if t.strip() else str(s or "")


def _norm(data: dict) -> dict:
    """把模型输出规范成引擎能渲染的形状；不删内容，只修块形状与缺省键。"""
    if not isinstance(data, dict):
        raise ValueError("模型返回的不是对象")
    secs = data.get("sections")
    if not isinstance(secs, list) or not secs:
        raise ValueError("模型没给 sections")
    fixed = []
    for s in secs:
        if not isinstance(s, dict):
            continue
        body = []
        for b in (s.get("body") or []):
            if not isinstance(b, (list, tuple)) or not b:
                continue
            kind = b[0]
            if kind in ("ul", "ol"):
                if len(b) >= 2 and isinstance(b[1], str):
                    b = [kind, [str(x) for x in b[1:]]]
                elif len(b) == 2 and isinstance(b[1], list):
                    b = [kind, [str(x) for x in b[1]]]
                else:
                    b = [kind, [str(x) for x in b[1:]]]
            elif kind == "table":
                if len(b) < 4:
                    continue
                head = [str(x) for x in (b[1] or [])]
                rows = []
                for r in (b[2] or []):
                    r = list(r) if isinstance(r, (list, tuple)) else [r]
                    if len(r) < len(head):
                        r += [""] * (len(head) - len(r))
                    rows.append([str(x) for x in r[:len(head)]])
                widths = [str(x) for x in (b[3] or [])]
                if len(widths) < len(head):
                    widths += ["%d%%" % max(10, 100 // max(1, len(head)))] * (len(head) - len(widths))
                b = ["table", head, rows, widths]
            elif kind == "eg":
                if len(b) < 4:
                    continue
                steps = b[2] if isinstance(b[2], (list, tuple)) else [b[2]]
                b = ["eg", str(b[1]), [str(x) for x in steps], str(b[3])]
            elif kind == "fig":
                # 2026-11-21：模型偶尔只给 [fig, 路径]（图注省了）。不再整块丢弃——
                #   渲染时会用清单里的页码补出「原件第 N 页（课件 p.N）」图注（R115 要求每张图有出处）。
                if len(b) < 2:
                    continue
                b = ["fig", str(b[1]), str(b[2]) if len(b) > 2 and b[2] else ""]
            elif kind == "q":
                if len(b) < 3:
                    continue
                b = ["q", str(b[1]), str(b[2])]
            elif kind in ("p", "h3", "eq"):
                if len(b) < 2:
                    continue
                txt = str(b[1])
                if kind == "p":
                    txt = _detemplate_text(txt)
                b = [kind, txt]
            elif kind == "code":
                if len(b) < 3:
                    continue
                b = ["code", str(b[1]), str(b[2])] + ([str(b[3])] if len(b) > 3 and b[3] else [])
            elif kind == "note":
                if len(b) < 3:
                    continue
                b = ["note", str(b[1]), str(b[2])]
            elif kind == "table_sym":
                # 公式后面那张「逐符号解释表」（内容门硬要求：eq 后 600 字符内必须有 table.sym）。
                # 模型可能给 [表头文字...] 也可能给 [[宽度, 表头]...]，两种都收。
                if len(b) < 3:
                    continue
                heads = list(b[1] or [])
                wid = "%d%%" % max(10, 100 // max(1, len(heads)))
                head = []
                for h in heads:
                    if isinstance(h, (list, tuple)) and len(h) >= 2:
                        head.append((str(h[0]), str(h[1])))
                    else:
                        head.append((wid, str(h)))
                rows = []
                for r in (b[2] or []):
                    r = list(r) if isinstance(r, (list, tuple)) else [r]
                    if len(r) < len(head):
                        r += [""] * (len(head) - len(r))
                    rows.append([str(x) for x in r[:len(head)]])
                if not head or not rows:
                    continue
                b = ["table_sym", head, rows]
            else:
                continue
            body.append(b)
        s["body"] = body
        s["lec"] = _detemplate_text(str(s.get("lec") or "").strip()) or "本节按课件顺序讲要点。"
    data["sections"] = [s for s in secs if isinstance(s, dict) and s.get("body")]
    if not data["sections"]:
        raise ValueError("规范化后没有可用正文块")
    for i, s in enumerate(data["sections"]):
        s["no"] = str(i)
    tail_no = len(data["sections"])
    for key in ("summary", "glossary", "appendix", "quiz"):
        d = data.get(key)
        if not isinstance(d, dict):
            continue
        d["no"] = str(tail_no)
        tail_no += 1
    for key, defaults in (("summary", {"head": ["要做什么", "要点", "怎么验"],
                                       "head_widths": ["26%", "42%", "32%"], "rows": [], "tail": ""}),
                          ("glossary", {"rows": []}),
                          ("appendix", {"symbols": [], "myths_title": "常见误解", "myths": []}),
                          ("quiz", {"items": []})):
        if not isinstance(data.get(key), dict):
            data[key] = dict(defaults)
        for k, v in defaults.items():
            data[key].setdefault(k, v)
    return data


def _glossary_rows(src: str, lang: str, model: str) -> list:
    sysmsg = ("你是药学讲义编辑。只从给定课件里抽取术语，不得编造。只输出 JSON 数组，"
              "不要代码围栏与注释。")
    if lang == "en":
        ask = ("From the slides below, extract 24 terms. Output a JSON array; each item is "
               "[Chinese term, English term, \"课件 p.N\", one-line English note]. Keep Chinese proper names. "
               "Cover definition, particle size/sieves, comminution, sieving, mixing, dosing, diluted powder, "
               "eutectic mixture, quality tests. Every page must be one given.\n\n")
    else:
        ask = ("从下面课件里抽 24 条术语，输出 JSON 数组，每条是 [中文, English, \"课件 p.N\", 一句中文解释]。"
               "覆盖散剂定义、粒度筛号、粉碎、筛分、混合、分剂量、倍散、低共熔、质量检查；"
               "每条页码必须是给定页；英文用药学通用译名。\n\n")
    out = client.chat([{"role": "system", "content": sysmsg},
                       {"role": "user", "content": ask + src}],
                      model=model, temperature=0.2, max_tokens=8000)
    try:
        rows = _json_of(out["text"])
    except Exception:  # noqa: BLE001
        # 术语是补充项：这一段没解析出来不该把整讲判死。
        return []
    if not isinstance(rows, list):
        return []
    fixed = []
    for r in rows:
        if isinstance(r, (list, tuple)) and len(r) >= 3:
            fixed.append([str(r[0]), str(r[1]), str(r[2]), str(r[3]) if len(r) > 3 else ""])
    return fixed


def _dump_raw(course: str, text: str, tag: str) -> str:
    """把模型「不是合法 JSON」的原文落盘。

    2026-11-21 用户只看到「[停] 补正文失败：JSONDecodeError(...)」——没有原文，连我都没法判断
    是多了个示例还是被截断。以后这条路上永远留一份 txt，路径会写进日志与报错里。
    """
    try:
        d = os.path.join(paths.data(course), "_trash")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "%s-%s.txt" % (tag, time.strftime("%Y%m%d-%H%M%S")))
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text or "")
        return p
    except Exception:  # noqa: BLE001
        return "(原文落盘失败)"


def _write_lesson(course: str, no: str, data: dict, lang: str, emit=print) -> str:
    path = lesson_path(course, no, lang)
    if lang == "zh" and os.path.isfile(path):
        bak = os.path.join(paths.data(course), "_trash", "draft-" + time.strftime("%Y%m%d-%H%M%S"))
        os.makedirs(bak, exist_ok=True)
        shutil.copy2(path, os.path.join(bak, os.path.basename(path)))
        emit("[备份] 旧数据 → %s" % os.path.join(bak, os.path.basename(path)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    head = "# -*- coding: utf-8 -*-\n"
    head += '"""%s · %s（DeepSeek 生成；出处按课件页标注，交人复核）"""\n\n' % (no, data.get("zh", ""))
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "LESSON = " + _pylit(data) + "\n")
    return path


def _page_chunks(blocks: list, limit: int) -> list:
    """按页把源文本切成 ≤limit 字符的段（不切页）。"""
    chunks, cur, size = [], [], 0
    for b in blocks:
        if cur and size + len(b) > limit:
            chunks.append(cur)
            cur, size = [], 0
        cur.append(b)
        size += len(b)
    if cur:
        chunks.append(cur)
    return chunks or [[]]


def _merge_parts(parts: list) -> dict:
    """多段生成的 LESSON 拼成一份：元信息取第一段，节按段顺序拼并重编号。

    2026-11-23 用户要求处理「超长课件」：以前超过 MAX_SRC 直接截断（后半本不参与生成）。
    现在按页切成多段分别生成，这里负责拼回去：
      · sections 按段顺序接起来（§0 导读只留第一段的，避免三份导读）；
      · summary / glossary / appendix / quiz 的列表合并去重（按首列/首项判重）；
      · 最后统一重编号 no=0,1,2…，保证渲染与内容门看到的仍然是「节号连续」。
    """
    base = dict(parts[0])
    secs = []
    for p in parts:
        for s in (p.get("sections") or []):
            if not isinstance(s, dict):
                continue
            if str(s.get("no")) == "0" and secs:
                continue
            secs.append(s)
    for i, s in enumerate(secs):
        s["no"] = str(i)
    base["sections"] = secs

    def _key(x):
        if isinstance(x, (list, tuple)) and x:
            return str(x[0]).strip().lower()
        if isinstance(x, dict):
            return str(x.get("zh") or x.get("en") or "").strip().lower()
        return str(x).strip().lower()

    for key, field in (("glossary", "rows"), ("appendix", "symbols"),
                       ("quiz", "items"), ("summary", "rows")):
        merged, seen = [], set()
        for p in parts:
            d = p.get(key)
            if not isinstance(d, dict):
                continue
            for item in (d.get(field) or []):
                k = _key(item)
                if k and k in seen:
                    continue
                seen.add(k)
                merged.append(item)
        if merged:
            base.setdefault(key, {})
            base[key][field] = merged
    tail = len(secs)
    for key in ("summary", "glossary", "appendix", "quiz"):
        if isinstance(base.get(key), dict):
            base[key]["no"] = str(tail)
            tail += 1
    return base


def _ask_lesson(sysmsg: str, body: str, fig_help: str, note: str,
                course: str, model: str, lang: str = "zh", emit=print) -> tuple:
    """问一次模型要 LESSON（原来那段「不合法就重试一次」的逻辑搬到这里，供分块调用复用）。"""
    npages = body.count("\u3010\u8bfe\u4ef6 p.")
    user = (("Slides (%d pages with text):\n\n%s\n\nProduce LESSON JSON in this shape:\n%s%s"
             % (npages, body, _SCHEMA, fig_help)) if lang == "en" else
            ("\u4e0b\u9762\u662f\u8bfe\u4ef6\u5168\u6587\uff08%d \u9875\u6709\u6587\u5b57\uff09\uff1a\n\n%s\n\n\u6309\u8fd9\u4e2a JSON \u7ed3\u6784\u8f93\u51fa LESSON\uff1a\n%s%s"
             % (npages, body, _SCHEMA, fig_help)))
    if note:
        user = note + "\n\n" + user
    out = client.chat([{"role": "system", "content": sysmsg}, {"role": "user", "content": user}],
                      model=model, temperature=0.3, max_tokens=30000)
    try:
        return _norm(_json_of(out["text"])), out
    except Exception as e1:  # noqa: BLE001
        # 2026-11-21 用户点「开始生成」只拿到一句「[停] 补正文失败：JSONDecodeError(...)」，
        #   界面等于死路。模型偶尔会多吐一段示例、或者输出被截断；这里把原文落盘、
        #   换更硬的提示再要一次，两次都不行才停（并告诉用户原文在哪）。
        dump1 = _dump_raw(course, out.get("text") or "", "draft-1")
        emit("[\u91cd\u8bd5] \u6a21\u578b\u8fd9\u6b21\u7ed9\u7684\u4e0d\u662f\u5408\u6cd5 JSON\uff08%s%s\uff09\uff1b\u539f\u6587\u5df2\u5b58 %s\uff0c\u6362\u4e00\u6b21\u66f4\u4e25\u683c\u7684\u63d0\u793a\u91cd\u6765\u3002"
             % (e1.__class__.__name__,
                "\uff0c\u8f93\u51fa\u88ab\u957f\u5ea6\u4e0a\u9650\u622a\u65ad" if out.get("finish_reason") == "length" else "",
                dump1))
        nudge = ("\u4e0a\u4e00\u6b21\u7684\u8f93\u51fa\u4e0d\u662f\u5408\u6cd5 JSON\uff08%s\uff09\u3002\u8bf7\u53ea\u8f93\u51fa**\u4e00\u4e2a** JSON \u5bf9\u8c61\uff1a"
                 "\u4e0d\u8981\u793a\u4f8b\u3001\u4e0d\u8981\u4ee3\u7801\u56f4\u680f\u3001\u4e0d\u8981\u6ce8\u91ca\u3001\u4e0d\u8981\u89e3\u91ca\uff1b\u5b57\u7b26\u4e32\u91cc\u4e0d\u8981\u51fa\u73b0\u672a\u8f6c\u4e49\u7684\u6362\u884c\u3002" % e1.__class__.__name__)
        out = client.chat([{"role": "system", "content": sysmsg},
                           {"role": "user", "content": user},
                           {"role": "assistant", "content": (out.get("text") or "")[:2000]},
                           {"role": "user", "content": nudge}],
                          model=model, temperature=0.1, max_tokens=30000)
        try:
            return _norm(_json_of(out["text"])), out
        except Exception as e2:  # noqa: BLE001
            dump2 = _dump_raw(course, out.get("text") or "", "draft-2")
            raise ValueError("\u6a21\u578b\u8fde\u7eed\u4e24\u6b21\u90fd\u6ca1\u7ed9\u51fa\u5408\u6cd5 JSON\uff08%s / %s\uff09\u3002\u539f\u6587\u5df2\u5b58\uff1a%s\u3001%s \u2014\u2014 \u628a\u8fd9\u884c\u53d1\u4f5c\u8005\uff0c\u6216\u76f4\u63a5\u518d\u70b9\u4e00\u6b21\u751f\u6210\u3002"
                             % (e1.__class__.__name__, e2.__class__.__name__, dump1, dump2)) from e2

def _load_lesson_data(course: str, no: str, lang: str = "zh") -> dict | None:
    """读现有 LESSON（升级详细版要在旧稿上刷新；读不到返回 None，不抛）。"""
    path = lesson_path(course, no, lang)
    if not os.path.isfile(path):
        return None
    try:
        spec = importlib.util.spec_from_file_location("lesson_%s_%s" % (no, lang), path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        data = getattr(mod, "LESSON", None)
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


def _citations(data: dict) -> set:
    """这份数据里所有「课件 p.N」的页码集合（扩写后必须只增不减）。"""
    try:
        return set(re.findall(r"课件\s*p\.\s*(\d+)", json.dumps(data, ensure_ascii=False)))
    except Exception:  # noqa: BLE001
        return set()


def _expansion_problems(old: dict, new: dict) -> list:
    """扩写守门：节数/节标题、已有出处、术语条数、自测题数都不许缩水。"""
    bad = []
    a, b = old.get("sections") or [], new.get("sections") or []
    if len(a) != len(b):
        bad.append("节数 %d → %d" % (len(a), len(b)))
    else:
        for i, (x, y) in enumerate(zip(a, b)):
            if str(x.get("zh") or "") != str(y.get("zh") or ""):
                bad.append("第 %d 节标题变了：%s → %s" % (i, x.get("zh"), y.get("zh")))
                break
    lost = sorted(_citations(old) - _citations(new), key=lambda s: int(s))
    if lost:
        bad.append("丢了 %d 处旧出处（p.%s）" % (len(lost), "、p.".join(lost[:6])))
    old_rows = (old.get("glossary") or {}).get("rows") or []
    new_rows = (new.get("glossary") or {}).get("rows") or []
    if len(new_rows) < len(old_rows):
        bad.append("术语表 %d → %d 条" % (len(old_rows), len(new_rows)))
    else:
        lost_terms = {str(r[0]) for r in old_rows if r} - {str(r[0]) for r in new_rows if r}
        if lost_terms:
            bad.append("术语表丢了 %d 条（%s）" % (len(lost_terms), "、".join(sorted(lost_terms)[:4])))
    old_q = len((old.get("quiz") or {}).get("items") or [])
    new_q = len((new.get("quiz") or {}).get("items") or [])
    if new_q < old_q:
        bad.append("自测题 %d → %d 道" % (old_q, new_q))
    return bad


def _ask_expand(sysmsg: str, base: dict, fig_help: str, lang: str, course: str,
                model: str, emit=print) -> tuple:
    """在已有 LESSON 上扩写（不重读原件全文）；输出必须保住旧稿结构与出处。"""
    payload = json.dumps(base, ensure_ascii=False, indent=1)
    if lang == "en":
        intro = ("Below is an existing handout LESSON. DEEPEN it; do not rewrite or reorganise it.\n"
                 "Rules: keep the same number and order of sections and the same section titles; "
                 "keep every existing body block and every 「课件 p.N」 citation; only add explanation, "
                 "examples, transitions and depth. Output the complete LESSON JSON.")
    else:
        intro = ("下面是一份已经成稿的讲义 LESSON。请只做「加深」，不要重写、不要重排：\n"
                 "· 保留 sections 的数量、顺序与每节 zh 标题；\n"
                 "· 保留全部已有 body 块与每一处「课件 p.N」出处，可以在段落后追加；\n"
                 "· 只补讲解、例题、过渡与易错点，不删旧内容、不改事实。\n"
                 "输出完整的 LESSON JSON。")
    user = intro + "\n\n" + payload + fig_help
    out = client.chat([{"role": "system", "content": sysmsg}, {"role": "user", "content": user}],
                      model=model, temperature=0.25, max_tokens=30000)
    try:
        data = _norm(_json_of(out["text"]))
    except Exception as e1:  # noqa: BLE001
        dump1 = _dump_raw(course, out.get("text") or "", "expand-1")
        emit("[重试] 扩写这次不是合法 JSON（%s）；原文已存 %s，换更硬的提示重来。"
             % (e1.__class__.__name__, dump1))
        nudge = ("上一次输出不是合法 JSON。只输出一个 JSON 对象：不要示例、不要代码围栏、不要注释；"
                 "字符串里不要出现未转义的换行。")
        out = client.chat([{"role": "system", "content": sysmsg},
                           {"role": "user", "content": user},
                           {"role": "assistant", "content": (out.get("text") or "")[:2000]},
                           {"role": "user", "content": nudge}],
                          model=model, temperature=0.1, max_tokens=30000)
        data = _norm(_json_of(out["text"]))
    problems = _expansion_problems(base, data)
    if problems:
        emit("[重试] 扩写没保住旧稿：%s；再要一次（这次只补不删）。" % "；".join(problems))
        dump2 = _dump_raw(course, json.dumps(data, ensure_ascii=False), "expand-reject")
        nudge = ("上一版破坏了旧稿：%s。请重新输出完整 LESSON：节数、节标题、已有段落、已有"
                 "「课件 p.N」出处、术语表与自测题都只能增加不能减少。上一版已存 %s，供核对。"
                 % ("；".join(problems), dump2))
        out = client.chat([{"role": "system", "content": sysmsg},
                           {"role": "user", "content": user},
                           {"role": "assistant", "content": json.dumps(data, ensure_ascii=False)[:2000]},
                           {"role": "user", "content": nudge}],
                          model=model, temperature=0.1, max_tokens=30000)
        data = _norm(_json_of(out["text"]))
        problems = _expansion_problems(base, data)
        if problems:
            raise ValueError("扩写连续两次没保住旧稿（%s）。旧文件没动；原文已落盘，可重试。"
                             % "；".join(problems))
    return data, out


def draft(course: str, no: str, lang: str = "zh", emit=print, model: str | None = None,
          save: bool = True, detail: str | None = None, weights: dict | None = None) -> dict:
    """导入的原件 → DeepSeek 写 LESSON → 落盘（中文 <no>.py / 英文 <no>.en.py）。

    2026-12-06：加了「详细程度」。已有低档稿、这次要高档次时，不重读原件重写，
    而是在旧 LESSON 上扩写（图也复用），保住旧节与旧出处；所以升级比重做省。
    """
    lang = "en" if str(lang).lower().startswith("en") else "zh"
    model = model or client.load_config()["model"]
    base = _load_lesson_data(course, no, lang)
    base_level = None
    if base and base.get("sections") and not base.get("stub"):
        base_level = ((base.get("profile") or {}).get("level")) or "compact"
    level = _profile.normalize(detail or base_level or _profile.DEFAULT)
    if base_level and _profile.rank(base_level) > _profile.rank(level):
        emit("[档位] 已有 %s 版，这次选的 %s 更低：保留现有稿，不降级重做"
             % (_profile.summary_line(base_level), _profile.summary_line(level)))
        level = base_level
    upgrading = bool(base_level and _profile.is_upgrade(base_level, level))
    targets = _profile.targets(level, weights)
    prof = _profile.profile_meta(level, weights)

    pdf, orig = source_of(course, no)
    emit("[原件] %s" % orig)
    blocks, ntext, total = page_blocks(pdf)
    src = "\n\n".join(blocks)
    if not src.strip():
        raise RuntimeError("这份 PDF 没有文字层（像是扫描件）：%s" % os.path.basename(pdf))
    if not upgrading:
        chunks = _page_chunks(blocks, MAX_SRC)
        emit("[源文本] %d 页有文字 / 共 %d 页 · %d 字符%s"
             % (ntext, total, len(src),
                "" if len(chunks) == 1
                else "（超过单次上限 %d，分 %d 段分别生成再拼）" % (MAX_SRC, len(chunks))))
    else:
        chunks = []
        emit("[升级] 在%s的基础上扩写 → %s（保留旧节、旧出处；原件全文不再进模型）"
             % (_profile.summary_line(base_level), _profile.summary_line(level)))
    fp, fs = fig_overrides(course, no)
    figs = extract_figures(pdf, course, no, emit=emit, fig_pages=fp, fig_skip=fs,
                           cap=int(targets.get("fig_cap") or MAX_FIGS))
    fig_help = _fig_help(figs, lang, int(targets.get("figs_per_section") or 1))
    if not figs:
        emit("[图] 这一讲没有可用课件页图（原因见上面的 [图] 日志）；讲义里不会出现原件图")
    sysmsg = (_SYS_EN if lang == "en" else _SYS_ZH) + _profile.prompt_block(level, lang, weights)
    # 图清单放在用户消息最后：模型最容易照最近读到的格式写（上面 _fig_help 有说明）。
    emit("[生成] %s · %s · %s" % (model, "全英（专有名称中文）" if lang == "en" else "全中（专业名称英文）",
                                  _profile.summary_line(level)))
    if upgrading:
        data, out = _ask_expand(sysmsg, base, fig_help, lang, course, model, emit=emit)
    else:
        parts, out = [], None
        for k, ch in enumerate(chunks, 1):
            note = ""
            if len(chunks) > 1:
                note = (("This is part %d of %d of the slides. Write ONLY the sections covered by these "
                         "pages (page numbers are marked 【课件 p.N】)." % (k, len(chunks))) if lang == "en"
                        else ("这是课件的第 %d/%d 段，只写这一段覆盖的页（页号见【课件 p.N】）。"
                              % (k, len(chunks))))
            data_k, out = _ask_lesson(sysmsg, "\n\n".join(ch), fig_help, note,
                                      course, model, lang, emit=emit)
            parts.append(data_k)
        data = _merge_parts(parts) if len(parts) > 1 else parts[0]
    # 2026-11-21（R115，用户「一点原件的图也看不到」）：模型编的图名不再「静默整块删掉」。
    #   这里只点数并说明；真正按清单修名 / 补图在渲染时做（_build_讲义.ensure_figures），
    #   于是旧数据重打一遍 PDF 也能把漏掉的原件图补上，不必再花钱重跑模型。
    n_model_figs = sum(1 for s in data.get("sections", []) for b in s.get("body", [])
                       if b and b[0] == "fig")
    if figs:
        emit("[图] 模型引用课件页图 %d 处（清单 %d 张）%s"
             % (n_model_figs, len(figs),
                "" if n_model_figs else "——正文没写 fig 块，渲染时会按清单补齐并记日志"))
    emit("[生成] 完成 %.1fs · 入 %d / 出 %d tokens（含思考 %d）"
         % (out["seconds"], out.get("usage", {}).get("prompt_tokens", 0),
            out.get("usage", {}).get("completion_tokens", 0),
            (out.get("usage", {}).get("completion_tokens_details") or {}).get("reasoning_tokens", 0)))
    rows = data.get("glossary", {}).get("rows") or []
    glossary_floor = max(GLOSSARY_MIN, int(targets.get("glossary_min") or 0))
    if len(rows) < glossary_floor:
        emit("[术语] 只有 %d 条，目标 %d 条，补一次" % (len(rows), glossary_floor))
        # 分块生成时 src 是整份课件（可能很长）：术语抽取只喂第一段，别再把词表那次调用顶爆
        extra = _glossary_rows("\n\n".join(chunks[0]) if len(chunks) > 1 else src, lang, model)
        if extra:
            data["glossary"]["rows"] = extra
            data["glossary"].setdefault("lec", "术语按出现顺序整理，便于对照课件页码。")
            data["glossary"].setdefault("zh", "术语表")
            data["glossary"].setdefault("en", "Glossary")
    # 导入的讲：原件名要留住（用户 2026-11-18「导入的项目不是原本的名字」）
    if "orig" not in data:
        if base and base.get("orig"):
            data["orig"] = base["orig"]
        else:
            try:
                old = _read_text(lesson_path(course, no, "zh"))
                mo = re.search(r'"orig":\s*"([^"]*)"', old)
                srcn = re.search(r'"源课件"\s*,\s*"([^"]+)"', old)
                zh = re.search(r'"zh":\s*"([^"]*)"', old)
                if mo:
                    data["orig"] = mo.group(1)
                elif srcn:
                    data["orig"] = os.path.splitext(srcn.group(1).split("/")[-1])[0]
                elif zh:
                    data["orig"] = zh.group(1)
                else:
                    data["orig"] = os.path.splitext(orig)[0]
            except Exception:  # noqa: BLE001
                data["orig"] = os.path.splitext(orig)[0]
    data["code"] = course
    data["no"] = no
    data["lang"] = lang
    data["profile"] = prof
    # 课件总页数：渲染时用它算「自动补图不超过总页数 1/3」的上限（R115，见 _build_讲义.ensure_figures）
    if total:
        data["figs_total"] = total
    title_src = data.get("en") if lang == "en" and data.get("en") else data.get("zh")
    title = re.sub(r"[\\/:*?\"<>|]+", "_", str(title_src or os.path.splitext(orig)[0]))
    data["zh"] = str(data.get("zh") or os.path.splitext(orig)[0])
    data.setdefault("en", "")
    data.setdefault("sub", "")
    # 升级时沿用旧文件名：同一语言只留一份成品，阅读器的中英切换也认这个名字
    if upgrading and base.get("out"):
        data["out"] = base["out"]
    else:
        data["out"] = "%s_%s_讲义%s.pdf" % (no, title, "_EN" if lang == "en" else "")
    data["meta"] = (base.get("meta") if upgrading and base.get("meta") else None) or [
        ["源课件", "%s/%s" % (ORIG_DIR, orig)],
        ["状态", "DeepSeek 生成 · 出处按课件页 · 待人工复核"],
    ]
    data.setdefault("tail", [])
    info = {"no": no, "lang": lang, "title": data["zh"], "sections": len(data["sections"]),
            "source": orig, "seconds": out["seconds"], "usage": out.get("usage", {}),
            "detail": level, "upgraded_from": base_level if upgrading else ""}
    if save:
        path = _write_lesson(course, no, data, lang, emit=emit)
        info["file"] = path
        emit("[落盘] %s" % path)
    return info


def main(argv: list) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="导入原件 → DeepSeek 写讲义数据")
    ap.add_argument("no")
    ap.add_argument("--course", default=paths.detect_course())
    ap.add_argument("--lang", default="zh", choices=["zh", "en"])
    ap.add_argument("--model", default="")
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args(argv)
    try:
        info = draft(a.course, a.no, a.lang, emit=print, model=(a.model or None), save=not a.no_save)
    except Exception as e:  # noqa: BLE001
        print("[失败] %r" % (e,))
        return 1
    print("[完成] %s" % json.dumps({k: v for k, v in info.items() if k != "usage"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
