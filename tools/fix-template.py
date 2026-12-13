# -*- coding: utf-8 -*-
r"""fix-template.py — 把已有讲次里「是什么：」「为什么：」「怎么用：」这类段首标签去掉（2026-12-09）

为什么要这条
    用户看详细版讲义（某门课 T01–T05）说：「说话太模板化了……全部都是 是什么： 为什么需要：
    怎么用： 易错点： 与前后节的联系」。引擎已经在 _draft._norm 里兜底（新生成的稿不会再带标签），
    但**已经落盘的讲次数据**不会自己变；这个脚本拿同一张标签表（_draft._TEMPLATE_LABEL）扫一遍，
    默认只报告，--apply 才改写（改写走 _draft._write_lesson，会先备份到 <课程>\_trash\draft-<时间>）。

它不做什么
    · 不补公式、不补符号表、不把术语注释写长——那三件是模型写的内容，只能重新生成（要花 API）。
    · 不改 PDF：改的是 LESSON 数据；要让已出的成品跟着变，得再渲染一次（同一份数据）。
    · 只认固定标签表；「注意：」「结论：」「前提：」这类真内容不动。

用法
    python -X utf8 tools\fix-template.py                     # 全部课程，只报告
    python -X utf8 tools\fix-template.py --course <课程代号>
    python -X utf8 tools\fix-template.py --course <课程代号> --apply
退出码：0 = 跑完（有可改项也算绿，红只代表跑不动）
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "engine"))

import _draft  # noqa: E402
import paths    # noqa: E402


def courses(only: str = "") -> list:
    """数据根 + 资源根里带 _lessons 的课程目录（DEMO 在资源根）。"""
    out = []
    for root in (paths.DATA_ROOT, paths.RES_ROOT):
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for name in names:
            if only and name != only:
                continue
            if os.path.isdir(os.path.join(root, name, "_lessons")) and name not in out:
                out.append(name)
    return out


def scan_course(code: str) -> list:
    lessons = os.path.join(paths.course_dir(code), "_lessons")
    rows = []
    for fn in sorted(os.listdir(lessons)):
        if not fn.endswith(".py"):
            continue
        no, lang = fn[:-3], "zh"
        if no.endswith(".en"):
            no, lang = no[:-3], "en"
        data = _draft._load_lesson_data(code, no, lang)
        if not data or not data.get("sections"):
            continue
        hits, total = 0, 0
        for s in data["sections"]:
            for b in s.get("body") or []:
                if b and b[0] == "p":
                    total += 1
                    if _draft._detemplate_text(b[1]) != b[1]:
                        hits += 1
        rows.append({"code": code, "no": no, "lang": lang, "file": fn,
                     "sections": len(data["sections"]), "paras": total, "hits": hits,
                     "notes": len(((data.get("glossary") or {}).get("rows") or [])),
                     "data": data})
    return rows


def apply_row(row: dict) -> str:
    data = row["data"]
    for s in data.get("sections") or []:
        body = []
        for b in s.get("body") or []:
            if b and b[0] == "p":
                b = ("p", _draft._detemplate_text(b[1]))
            body.append(b)
        s["body"] = body
        s["lec"] = _draft._detemplate_text(s.get("lec") or "")
    return _draft._write_lesson(row["code"], row["no"], data, row["lang"], emit=print)


def main(argv: list) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    only = ""
    if "--course" in argv:
        i = argv.index("--course")
        if i + 1 >= len(argv):
            print("用法错：--course 后面要跟课程代号")
            return 2
        only = argv[i + 1]
    do_apply = "--apply" in argv
    rows = []
    for code in courses(only):
        try:
            rows += scan_course(code)
        except Exception as e:  # noqa: BLE001
            print("[红] %s 扫不动：%r" % (code, e))
    if not rows:
        print("没找到任何讲次数据（课程根：%s）" % paths.DATA_ROOT)
        return 1
    tot_par = tot_hit = 0
    print("%-12s %-6s %-4s %6s %6s %6s %6s" % ("课程", "讲号", "语言", "节", "段", "带标签", "术语"))
    for r in rows:
        tot_par += r["paras"]
        tot_hit += r["hits"]
        print("%-12s %-6s %-4s %6d %6d %6d %6d"
              % (r["code"], r["no"], r["lang"], r["sections"], r["paras"], r["hits"], r["notes"]))
    print("合计：%d 讲 · %d 段 · 其中段首带模板标签 %d 段" % (len(rows), tot_par, tot_hit))
    if not do_apply:
        print("只看了没动盘。确认后加 --apply 改写（会先备份到 <课程>\\_trash\\draft-<时间>）。")
        return 0
    changed = 0
    for r in rows:
        if not r["hits"]:
            continue
        path = apply_row(r)
        changed += 1
        print("[改] %s → %s" % (r["file"], path))
    print("改了 %d 讲；PDF 要重新渲染才会跟着变。" % changed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
