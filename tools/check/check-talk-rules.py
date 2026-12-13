# -*- coding: utf-8 -*-
r"""check-talk-rules.py — 讲得「不像模板」「有公式有符号」「拼版页要切图」（2026-12-09 用户定）

用户原话
    「羽毛笔的详细模式也有几个问题：第一，如果原课件是这种网格格式，他不会筛选，而直接粘贴上去了；
      第二，说话太模板化了……全部都是 是什么： 为什么需要： 怎么用： 易错点： 与前后节的联系」
    「注释都太短了，有一些词没办法只通过一句话去解释；很多地方的公式和符号没有；
      很多都只是堆料而没有详细讲到重点。」

判据（六项，造样本量，不读字符串猜）
    A 提示词立住：_SYS_ZH / _SYS_EN 都写了「段首不许用模板标签」「有公式必须 eq 块」「术语解释 2 句 30-60 字」。
    B 档位补充要求立住：详细档不再要求「每节按四层展开」，改为按节型选骨架，且给出 eq 数量与注释字数。
    C 兜底去标签有效：_detemplate_text 把 6 种标签削掉，且不碰「注意：」「结论：」「前提：」。
    D 端到端：一份全是标签的 LESSON 过 _norm 之后，段首标签 0 处，段落数不变（不删内容）。
    E 拼版页切图：造一页 2×3 的讲义拼版（6 张幻灯片），导出必须是 pNNN_1…pNNN_6 六张单张，
      不许出现整页 pNNN.png；单页单张的普通课件仍导出 pNNN.png（不许把老路弄坏）。
    F 已落盘讲次体检：现有 LESSON 里段首标签必须为 0（迁移过的库）；没迁移的讲在红里点名。

用法
    python -X utf8 tools\check\check-talk-rules.py
    python -X utf8 tools\check\check-talk-rules.py --selftest   # 把兜底关掉，证明会红
退出码：0 全绿 / 1 有红 / 2 没查（缺 pymupdf / PIL）
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "engine"))

OK, RED = [], []


def chk(cond, name, detail=""):
    (OK if cond else RED).append(name + (("：" + detail) if detail else ""))


def load_draft():
    spec = importlib.util.spec_from_file_location("pluma_talk_uut", os.path.join(ROOT, "engine", "_draft.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rule_ab(mod):
    zh, en = mod._SYS_ZH, mod._SYS_EN
    need_zh = ["段首不许写", "eq 块", "table_sym", "30-60 字"]
    miss = [k for k in need_zh if k not in zh]
    chk(not miss, "A1 中文提示词写了去模板化 / 公式 / 注释长度", "缺 " + "、".join(miss) if miss else "三条都在")
    need_en = ["never open a paragraph with a label", "eq block", "table_sym", "30-60"]
    miss = [k for k in need_en if k not in en]
    chk(not miss, "A2 英文提示词写了同样三条", "缺 " + "、".join(miss) if miss else "三条都在")
    import _profile
    pb = _profile.prompt_block("detailed")
    chk("四层展开" not in pb, "B1 详细档不再强制「四层展开」", "已删掉固定的四层骨架")
    chk("按这一节自己的内容类型定" in pb and "eq 块至少 3 个" in pb and "table_sym" in pb
        and "30-60 字" in pb,
        "B2 详细档改成按节型选骨架 + 公式与注释的字数", "节型 + eq≥3 + 每条跟 table_sym + 注释 30-60 字")


def rule_cd(mod):
    cases = [("是什么：这是一门课。", "这是一门课。"),
             ("为什么需要：状态价值回答我在哪。", "状态价值回答我在哪。"),
             ("怎么用：评分表当投入指南。", "评分表当投入指南。"),
             ("易错点：把理解当成全部。", "把理解当成全部。"),
             ("与前后节的联系：本节只是地图。", "本节只是地图。"),
             ("<b>概念展开：</b>折扣因子在 0 到 1 之间。", "折扣因子在 0 到 1 之间。")]
    bad = [(s, mod._detemplate_text(s), want) for s, want in cases if mod._detemplate_text(s) != want]
    chk(not bad, "C1 六种模板标签都被削掉", "样例 %d 条" % len(cases) if not bad else "反例 %r" % (bad[:2],))
    keep = ["注意：这一条是真内容。", "结论：先给结论。", "前提：课件 p.3 假设奖励已知。"]
    bad = [s for s in keep if mod._detemplate_text(s) != s]
    chk(not bad, "C2 真内容标签不动", "注意 / 结论 / 前提 三条原样" if not bad else "被误削 %r" % (bad,))

    data = {"sections": [{"no": "0", "zh": "导读", "lec": "是什么：本讲讲这条主线。",
                          "body": [("p", "是什么：甲。"), ("p", "为什么：乙。"),
                                   ("p", "怎么用：丙。"), ("p", "易错点：丁。"),
                                   ("p", "注意：戊。"), ("ul", ["要点一"])]}]}
    out = mod._norm(data)
    body = out["sections"][0]["body"]
    paras = [b[1] for b in body if b[0] == "p"]
    left = [x for x in paras if mod._detemplate_text(x) != x]
    chk(len(paras) == 5 and not left, "D1 过 _norm 后段首标签 0 处、段数不变",
        "段 %d · 残留 %d" % (len(paras), len(left)))
    chk(out["sections"][0]["lec"] == "本讲讲这条主线。", "D2 章节引言也去标签", repr(out["sections"][0]["lec"]))
    d2 = {"sections": [{"no": "1", "zh": "x", "lec": "y",
                        "body": [("eq", "V(s) = max_a Q(s,a)"),
                                 ("table_sym", ["符号", "读法·含义", "取值"],
                                  [["V(s)", "状态价值", "实数"]])]}]}
    o2 = mod._norm(d2)
    ts = [b for b in o2["sections"][0]["body"] if b[0] == "table_sym"]
    chk(len(ts) == 1 and ts[0][1][0][1] == "符号" and ts[0][2][0][0] == "V(s)",
        "D3 模型给的 table_sym 过 _norm 不丢（内容门要它）",
        "表头 %r / 首行 %r" % (ts[0][1][0] if ts else None, ts[0][2][0] if ts else None))


def build_handout(path: str) -> None:
    """造一页 2×3 的讲义拼版：同一张底图摆 6 格，每格一句不同的文字（=6 张幻灯片）。"""
    import pymupdf
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="talk-bg-")
    try:
        bg = os.path.join(tmp, "bg.png")
        Image.new("RGB", (1024, 768), (250, 248, 240)).save(bg)
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        for r in range(3):
            for c in range(2):
                x0 = 37.4 + c * 279.5
                y0 = 58.2 + r * 261.0
                rect = pymupdf.Rect(x0, y0, x0 + 240.8, y0 + 180.6)
                page.insert_image(rect, filename=bg)
                page.insert_text((x0 + 12, y0 + 30), "Slide %d%d title" % (r + 1, c + 1), fontsize=11)
        doc.save(path)
        doc.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def build_single(path: str) -> None:
    """造一份普通单页单张课件（每页一张图 + 一句文字）。"""
    import pymupdf
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="talk-single-")
    try:
        img = os.path.join(tmp, "fig.png")
        Image.new("RGB", (900, 600), (60, 120, 170)).save(img)
        doc = pymupdf.open()
        for i in range(1, 4):
            page = doc.new_page(width=595, height=842)
            page.insert_image(pymupdf.Rect(60, 120, 500, 420), filename=img)
            page.insert_text((60, 90), "plain slide %d" % i, fontsize=12)
        doc.save(path)
        doc.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def rule_e(mod, tmp: str) -> None:
    import paths
    paths.DATA_ROOT = os.path.join(tmp, "data")
    os.makedirs(os.path.join(paths.DATA_ROOT, "CASE"), exist_ok=True)
    pdf = os.path.join(tmp, "handout.pdf")
    build_handout(pdf)
    logs = []
    figs = mod.extract_figures(pdf, "CASE", "T01", emit=logs.append, cap=20)
    names = sorted(os.path.basename(rel) for rel, _pg in figs)
    want = ["p001_%d.png" % k for k in range(1, 7)]
    chk(names == want, "E1 2×3 拼版页切成 6 张单张（不贴整页）", "导出 %r" % (names,))
    chk(all(pg == 1 for _rel, pg in figs), "E2 每张的页码仍是 p.1（图注/跳转口径不变）",
        "页码 %r" % sorted({pg for _rel, pg in figs}))
    chk("p001.png" not in names, "E3 拼版页不再导出整页 pNNN.png", "整页图 %r" % ("p001.png" if "p001.png" in names else "没有"))
    hints = getattr(figs, "hints", {}) or {}
    chk(len(hints) == 6 and all(hints.get(rel) for rel, _pg in figs),
        "E4 每张都带「这一张是…」提示（模型才能选对）", "提示 %d 条" % len(hints))
    chk(any("拼版" in s for s in logs), "E5 日志说明「按格切」而不是整页贴",
        next((s for s in logs if "拼版" in s), "日志里没有"))
    # 普通单页单张：老路必须还在
    pdf2 = os.path.join(tmp, "single.pdf")
    build_single(pdf2)
    figs2 = mod.extract_figures(pdf2, "CASE", "T02", emit=logs.append)
    names2 = sorted(os.path.basename(rel) for rel, _pg in figs2)
    chk(len(names2) == 3 and all(n.startswith("p0") and "_" not in n for n in names2),
        "E6 普通课件仍是每页一张 pNNN.png（老路没坏）", "导出 %r" % (names2,))


def rule_f(mod) -> None:
    import paths
    bad_rows = []
    total = 0
    for root in (paths.DATA_ROOT, paths.RES_ROOT):
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for code in names:
            ld = os.path.join(root, code, "_lessons")
            if not os.path.isdir(ld):
                continue
            for fn in sorted(os.listdir(ld)):
                if not fn.endswith(".py"):
                    continue
                no, lang = fn[:-3], "zh"
                if no.endswith(".en"):
                    no, lang = no[:-3], "en"
                try:
                    data = mod._load_lesson_data(code, no, lang)
                except Exception:  # noqa: BLE001
                    continue
                if not data or not data.get("sections"):
                    continue
                n = sum(1 for s in data["sections"] for b in (s.get("body") or [])
                        if b and b[0] == "p" and mod._detemplate_text(b[1]) != b[1])
                if n:
                    total += n
                    bad_rows.append("%s/%s(%d)" % (code, no, n))
    chk(not bad_rows, "F 已落盘讲次没有段首模板标签",
        "干净" if not bad_rows else "共 %d 段：%s（跑 python tools\\fix-template.py --course <课> --apply）"
        % (total, "、".join(bad_rows[:6])))


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    tmp = tempfile.mkdtemp(prefix="pluma-talk-")
    try:
        try:
            mod = load_draft()
            import pymupdf  # noqa: F401
            from PIL import Image  # noqa: F401
        except Exception as e:  # noqa: BLE001
            print("[红] 没查成：%r（缺 pymupdf / Pillow / _draft 导入失败）" % (e,))
            return 2
        if "--selftest" in sys.argv:
            # 造坏：把兜底换成空操作，C/D/F 必须红
            mod._detemplate_text = lambda s: s
            rule_cd(mod)
            rule_f(mod)
            red = [x for x in RED]
            print(("[绿] " if red else "[红] ") + "自测：关掉去标签兜底 → 必须红（当前 %d 红）" % len(red))
            return 0 if red else 1
        rule_ab(mod)
        rule_cd(mod)
        try:
            rule_e(mod, tmp)
        except Exception as e:  # noqa: BLE001
            RED.append("E 拼版切图没量成：%r" % (e,))
        try:
            rule_f(mod)
        except Exception as e:  # noqa: BLE001
            RED.append("F 已落盘讲次没查成：%r" % (e,))
        for x in OK:
            print("  [绿] " + x)
        for x in RED:
            print("  [红] " + x)
        print("结论：%d/%d 绿 · %d 红" % (len(OK), len(OK) + len(RED), len(RED)))
        return 0 if not RED else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
