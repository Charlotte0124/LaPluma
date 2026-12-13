# -*- coding: utf-8 -*-
r"""check-dual-lang.py — 单本中英双版 / 合订本只中文 / 详细程度升级（2026-12-06 用户定）

为什么有这条
    用户这一轮定了三件事，都是「说得到、代码里未必做得到」的口径：
      ① 单本默认出中文 + 英文两份，阅读页能切换；
      ② 合订本只出中文，选英文要给出能照做的理由（不是一句「暂不支持」）；
      ③ 一讲每种语言只留一份成品；精简版升详细版要在旧稿上扩写，不重读原件重写。
    这三件事横跨 server / engine / 数据文件，任何一处单改都会「界面看着对、跑起来不对」。
    所以这里用假模型、临时课程真跑一遍，不联网、不花钱、不碰真实课程。

判据
  D1 语言清单：单本默认 zh+en；合订本默认 zh；显式 langs 照给；合订本选 en 能识别
  D2 详细程度：compact 不追加提示词；detailed 追加段数/术语目标；权重可插值；升级判定正确
  D3 升级路径：已有 compact 稿 + 目标 detailed → 只在旧稿上扩写一次；落盘带 profile；文件名不变
  D4 扩写守门：模型删节/删出处 → 拒绝落盘，旧文件不动（避免「越改越少」）
  D5 图缓存：同一份课件第二次抽图直接复用，不重导
  D6 成品唯一 + 中英原件：同语言旧成品移走、只留一份；siblings 能答中/英/原件

用法：python -X utf8 tools\check\check-dual-lang.py [--selftest]
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = tempfile.mkdtemp(prefix="pluma-dual-")
os.environ["PLUMA_DATA"] = TMP
os.environ["PLUMA_HOME"] = os.path.join(TMP, "home")
for p in (ROOT, os.path.join(ROOT, "engine"), os.path.join(ROOT, "ui")):
    sys.path.insert(0, p)

import paths  # noqa: E402
import pymupdf  # noqa: E402


def make_course(code="CASE", pages=6):
    c = os.path.join(TMP, code)
    for d in ("_lessons", "00_原件", "01_讲义"):
        os.makedirs(os.path.join(c, d), exist_ok=True)
    doc = pymupdf.open()
    for i in range(1, pages + 1):
        pg = doc.new_page(width=420, height=595)
        pg.insert_text((60, 100), "第%d页：主题%d的讲解要点若干字" % (i, i), fontsize=14, fontname="china-s")
    doc.save(os.path.join(c, "00_原件", "Deck.pdf"))
    doc.close()
    return c


def base_lesson():
    rows = [["术语%d" % i, "term %d" % i, "课件 p.1", "解释 %d" % i] for i in range(20)]
    return {
        "zh": "测试讲义", "en": "Test Handout", "sub": "副标题", "orig": "Deck.pdf",
        "out": "X04_测试讲义_讲义.pdf",
        "sections": [
            {"no": "0", "zh": "本讲导读", "en": "Intro", "lec": "导读怎么读",
             "lec_points": [["要点", "课件 p.1"]], "body": [["p", "导读正文（课件 p.1）。"]]},
            {"no": "1", "zh": "第一节", "en": "Section 1", "lec": "第一节讲什么",
             "lec_points": [["要点", "课件 p.1"]],
             "body": [["p", "第一节正文（课件 p.1）。"], ["eg", "题", ["步骤一"], "答案"]]},
        ],
        "glossary": {"no": "2", "zh": "术语表", "en": "Glossary", "rows": rows},
        "summary": {"no": "3", "zh": "小结", "en": "Summary", "rows": [["做什么", "要点", "怎么验"]]},
        "appendix": {"no": "4", "zh": "附录", "en": "Appendix", "symbols": [], "myths": []},
        "quiz": {"no": "5", "zh": "自测", "en": "Quiz", "items": [["问", "答 回看 §1"]]},
    }


def write_lesson(c, no, data):
    path = os.path.join(c, "_lessons", no + ".py")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# -*- coding: utf-8 -*-\nLESSON = " + repr(data) + "\n")
    return path


def expanded(base, drop=False):
    d = copy.deepcopy(base)
    if drop:
        d["sections"] = d["sections"][:1]
        d["glossary"]["rows"] = d["glossary"]["rows"][:10]
        return d
    d["sections"][1]["body"].append(["p", "新增的深入讲解（课件 p.2）。"])
    d["sections"][1]["body"].append(["eg", "第二题", ["一", "二", "三"], "答案"])
    d["glossary"]["rows"] = d["glossary"]["rows"] + [["术语x", "term x", "课件 p.2", "补充"]]
    d["quiz"]["items"] = d["quiz"]["items"] + [["综合题", "答 回看 §1"]]
    return d


def run(selftest=False):
    fails = []

    # ---- D1 语言清单 ----
    import server
    cases = [
        ("single", {}, ["zh", "en"], "单本默认中英两份"),
        ("single", {"lang": "zh"}, ["zh"], "单本老参数只要中文"),
        ("single", {"langs": ["zh"]}, ["zh"], "单本显式只要中文"),
        ("book", {}, ["zh"], "合订本默认中文"),
        ("book", {"lang": "en"}, ["en"], "合订本老参数选英文"),
        ("book", {"langs": ["zh", "en"]}, ["zh", "en"], "合订本显式两种都要"),
    ]
    for form, body, want, name in cases:
        got = server.generate_langs(form, body)
        if got != want:
            fails.append("D1 %s：得到 %r，应为 %r" % (name, got, want))
    if not any(x.startswith("D1") for x in fails):
        print("[绿] D1 语言清单：%d 组" % len(cases))

    # ---- D2 详细程度 ----
    import _profile
    if _profile.prompt_block("compact") != "":
        fails.append("D2 compact 仍追加了提示词（会改变现有口径）")
    if _profile.normalize(None) != "standard":
        fails.append("D2 默认档位不是标准（界面只留标准 / 详细）")
    det = _profile.prompt_block("detailed", "zh")
    # 2026-12-09：原来这里要求「四层展开」，用户说「说话太模板化了……全部都是 是什么 / 为什么 / 怎么用 /
    #   易错点 / 与前后节的联系」，所以详细档改成「按节型选骨架」，关键词跟着换（判据与提示词同一份口径）。
    for kw in ("4-7 段", "32 条", "6-8 题", "按这一节自己的内容类型定", "eq 块至少"):
        if kw not in det:
            fails.append("D2 detailed 提示词缺「%s」" % kw)
    if "四层展开" in det:
        fails.append("D2 detailed 又回到了「四层展开」模板骨架")
    if not _profile.is_upgrade("compact", "detailed") or _profile.is_upgrade("detailed", "compact"):
        fails.append("D2 升级判定反了")
    if _profile.targets("compact", {"depth": 100, "breadth": 100, "examples": 100, "figures": 100,
                                    "terms": 100, "exercises": 100, "code": 100,
                                    "structure": 100})["paragraphs"] == (2, 4):
        fails.append("D2 权重拉满后段落目标没变（权重没接上）")
    if not any(x.startswith("D2") for x in fails):
        print("[绿] D2 详细程度：提示词 / 档位 / 权重")

    # ---- D3/D4 升级与守门 ----
    c = make_course()
    no = "X04"
    zh = write_lesson(c, no, base_lesson())
    import _draft
    calls = []
    state = {"drop": False}

    def fake_chat(messages, **kw):
        calls.append(messages)
        return {"text": json.dumps(expanded(base_lesson(), state["drop"]), ensure_ascii=False),
                "seconds": 0.01, "usage": {}, "finish_reason": "stop"}

    old_chat, old_cfg = _draft.client.chat, _draft.client.load_config
    _draft.client.chat, _draft.client.load_config = fake_chat, (lambda: {"model": "fake"})
    try:
        info = _draft.draft("CASE", no, "zh", emit=lambda s: None, detail="detailed")
        if info.get("upgraded_from") != "compact" or info.get("detail") != "detailed":
            fails.append("D3 没有走升级路径：%r" % info)
        if not calls or "下面是一份已经成稿的讲义" not in calls[0][-1]["content"]:
            fails.append("D3 升级提示词里没有旧稿（可能在重写）")
        text = open(zh, encoding="utf-8").read()
        if '"profile"' not in text and "'profile'" not in text:
            fails.append("D3 落盘没有 profile 字段")
        if "X04_测试讲义_讲义.pdf" not in text:
            fails.append("D3 升级后成品名变了（应沿用旧文件，保证同语言只有一份）")

        # D4 要回到「compact → detailed」才会走扩写守门；此时文件已是 detailed，先重置成 compact。
        write_lesson(c, no, base_lesson())
        zh = os.path.join(c, "_lessons", no + ".py")
        before = open(zh, encoding="utf-8").read()
        state["drop"] = True
        calls.clear()
        try:
            _draft.draft("CASE", no, "zh", emit=lambda s: None, detail="detailed")
        except Exception:  # noqa: BLE001
            pass
        else:
            fails.append("D4 删节/删出处的扩写被接受了（守门没生效）")
        after = open(zh, encoding="utf-8").read()
        if before != after:
            fails.append("D4 被拒绝的扩写改动了旧文件")
    finally:
        _draft.client.chat, _draft.client.load_config = old_chat, old_cfg

    # ---- D5 图缓存 ----
    logs1, logs2 = [], []
    pdf = os.path.join(c, "00_原件", "Deck.pdf")
    _draft.extract_figures(pdf, "CASE", no, emit=logs1.append)
    figs2 = _draft.extract_figures(pdf, "CASE", no, emit=logs2.append)
    if not figs2:
        fails.append("D5 第二次抽图拿不到图")
    if not any("复用" in x for x in logs2):
        fails.append("D5 第二次抽图没有复用（重导了）")

    # ---- D6 成品唯一 + siblings ----
    d = os.path.join(c, "01_讲义")
    for fn in ("X04_A_讲义.pdf", "X04_OLD_讲义.pdf", "X04_A_讲义_EN.pdf"):
        doc = pymupdf.open(); doc.new_page(); doc.save(os.path.join(d, fn)); doc.close()
    removed = server.prune_lesson_products("CASE", no, "zh", "X04_A_讲义.pdf")
    if removed != ["X04_OLD_讲义.pdf"]:
        fails.append("D6 同语言旧成品没清对：%r" % removed)
    prods = server.lesson_products("CASE", no)
    if {x["name"] for x in prods} != {"X04_A_讲义.pdf", "X04_A_讲义_EN.pdf"}:
        fails.append("D6 成品不是「一中一英」：%r" % [x["name"] for x in prods])
    sib = server.lesson_siblings("CASE", "CASE/01_讲义/X04_A_讲义.pdf")
    if not (sib.get("ok") and sib.get("zh") and sib.get("en")):
        fails.append("D6 siblings 没认出中英两份：%r" % sib)
    bad = server.book_lang_error("CASE")
    if bad.get("code") != "book_zh_only" or "阅读页" not in bad.get("how", ""):
        fails.append("D6 合订本拒绝理由不够细：%r" % bad)

    if not [x for x in fails if x.startswith(("D3", "D4", "D5", "D6"))]:
        print("[绿] D3–D6 升级 / 守门 / 图缓存 / 成品唯一 / siblings")

    if selftest:
        # 把守门弄坏（永远返回没问题）→ D4 必须变红；这里只验判据本身有效。
        orig = _draft._expansion_problems
        try:
            _draft._expansion_problems = lambda a, b: []
            state["drop"] = True
            write_lesson(c, no, base_lesson())
            _draft.client.chat, _draft.client.load_config = fake_chat, (lambda: {"model": "fake"})
            try:
                _draft.draft("CASE", no, "zh", emit=lambda s: None, detail="detailed")
                print("[过] 守门被拆掉 → 删节稿被接受（判据能变红）")
                return 0
            except Exception:  # noqa: BLE001
                print("[失败] 守门拆掉后仍被拒（另有拦截，D4 假绿）")
                return 1
        finally:
            _draft._expansion_problems = orig
            _draft.client.chat, _draft.client.load_config = old_chat, old_cfg

    for f in fails:
        print("[红] " + f)
    print("结论：6 项 · %s" % ("全绿" if not fails else "有红 %d" % len(fails)))
    return 0 if not fails else 1


def main():
    try:
        return run("--selftest" in sys.argv)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
