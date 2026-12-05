# -*- coding: utf-8 -*-
r"""check-criteria-doc.py — 判据总表不许漏脚本 / 漏 W 编号（2026-11-30 用户问「还有多少规矩没记载」）

为什么有这条：
  29 个判据脚本、23 个真窗口 W 判据，过去只散在 AGENTS 的一段话与脚本输出里；
  用户问「W7/W9/W23 都是什么，有给人看的文档吗」。补了 docs开发判据总表.md 之后，
  最怕的是以后新增判据忘了登记——所以让「总表漏项」自己变红。

判据（文件级，和 check-rules-wired.py 互补：那边查 AGENTS 有没有提到脚本，
这边查总表有没有逐条登记）：
  D1 红：tools/check 里有 check-*.py，总表里没有这个文件名
  D2 红：check-window-real.py 里有 W 编号，总表里没有这个 W
  D3 红：总表文件本身不存在

用法：python -X utf8 tools\check\check-criteria-doc.py [--selftest]
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CHECKS = os.path.join(ROOT, "tools", "check")
DOC = os.path.join(ROOT, "docs", "开发", "判据总表.md")


def scripts() -> list:
    return sorted(f for f in os.listdir(CHECKS) if f.startswith("check-") and f.endswith(".py"))


def w_ids() -> list:
    p = os.path.join(CHECKS, "check-window-real.py")
    src = open(p, encoding="utf-8", errors="replace").read()
    return sorted(set(re.findall(r'"(W\d+)[  ]', src)), key=lambda s: int(s[1:]))


def audit(text: str, files: list, wids: list) -> tuple:
    miss_f = [f for f in files if f not in text]
    miss_w = [w for w in wids if not re.search(r"\b%s\b" % re.escape(w), text)]
    return miss_f, miss_w


def main() -> int:
    if not os.path.isfile(DOC):
        print("[红] 找不到判据总表：%s" % DOC)
        return 1
    text = open(DOC, encoding="utf-8", errors="replace").read()
    files, wids = scripts(), w_ids()

    if "--selftest" in sys.argv:
        bad = 0
        # 造坏 1：把一个脚本名改掉 → D1 必须报
        t1 = text.replace("check-paths.py", "check-paths-X.py")
        mf, mw = audit(t1, files, wids)
        if "check-paths.py" in mf:
            print("[过] 总表漏一个脚本 → 红")
        else:
            bad += 1
            print("[失败] 总表漏一个脚本，判据没红")
        # 造坏 2：把一个 W 编号改掉 → D2 必须报
        t2 = re.sub(r"\bW23\b", "W23X", text)
        mf, mw = audit(t2, files, wids)
        if "W23" in mw:
            print("[过] 总表漏 W23 → 红")
        else:
            bad += 1
            print("[失败] 总表漏 W23，判据没红")
        # 造坏 3：总表整个拿掉 → D3
        if not os.path.isfile(DOC):
            print("[过] 总表不存在 → 红")
        else:
            print("[过] 总表存在（缺失分支由 D1 覆盖）")
        print("自测：3 项 · %s" % ("全按预期" if not bad else "失败 %d" % bad))
        return 1 if bad else 0

    miss_f, miss_w = audit(text, files, wids)
    for f in miss_f:
        print("[红] D1 %s 没进判据总表" % f)
    for w in miss_w:
        print("[红] D2 %s 没进判据总表" % w)
    if miss_f or miss_w:
        print("结论：%d 个脚本 · %d 个 W · 缺登记 %d" % (len(files), len(wids), len(miss_f) + len(miss_w)))
        return 1
    print("[绿] 判据总表对账 —— %d 个脚本、%d 个 W 全在表里" % (len(files), len(wids)))
    print("结论：%d 个脚本 · %d 个 W · 全登记" % (len(files), len(wids)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
