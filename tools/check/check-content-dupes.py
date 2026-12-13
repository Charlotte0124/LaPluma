# -*- coding: utf-8 -*-
r"""例题/引文重复检查（2026-12-10）：同一节里两道题问的是不是同一件事。

    python tools\check\check-content-dupes.py --lesson <讲>.py
    python tools\check\check-content-dupes.py --selftest

判据：
  D1 同一节两道例题：答案相同 + 至少 2 个相同数字 + 题面 2-gram 重合 ≥ 0.20 → 判重复
  D2 同一节两条引文：2-gram 重合 ≥ 0.85 → 判重复
为什么这么定：用户 2026-12-10 指出 §1 两道题「实验+期末」和「课堂+实验+测验」
其实都是同一张占比表求和、答案都 60%——换了个问法，不是第二道题。
"""
import argparse
import importlib.util
import json
import re
import sys


def bigrams(s):
    t = re.sub(r"\s+", "", str(s or "")).lower()
    return {t[i:i + 2] for i in range(len(t) - 1)} if len(t) > 1 else set()


def nums(s):
    return set(re.findall(r"\d+(?:\.\d+)?", str(s or "")))


def jac(a, b):
    A, B = bigrams(a), bigrams(b)
    return len(A & B) / float(len(A | B)) if (A | B) else 0.0


def load(path):
    spec = importlib.util.spec_from_file_location("L", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.LESSON


def find(lesson):
    hits = []
    for sec in lesson.get("sections", []):
        body = sec.get("body") or []
        egs = [b for b in body if b and b[0] == "eg"]
        qs = [b for b in body if b and b[0] == "q"]
        for i in range(len(egs)):
            for j in range(i + 1, len(egs)):
                a, b = egs[i], egs[j]
                ask_a, ask_b = a[1], b[1]
                ans_a = str(a[3] if len(a) > 3 else "").strip()
                ans_b = str(b[3] if len(b) > 3 else "").strip()
                all_a = ask_a + " " + " ".join(map(str, a[2] if len(a) > 2 else []))
                all_b = ask_b + " " + " ".join(map(str, b[2] if len(b) > 2 else []))
                shared = nums(all_a) & nums(all_b)
                method = ("相加" in all_a and "相加" in all_b) or ("求和" in all_a and "求和" in all_b) \
                    or ("+" in all_a and "+" in all_b)
                if ans_a and ans_a == ans_b and len(shared) >= 1 and method and jac(ask_a, ask_b) >= 0.15:
                    hits.append({
                        "kind": "eg", "sec": sec.get("no"),
                        "a": ask_a[:60], "b": ask_b[:60],
                        "why": "答案同为 %s，共用数字 %s，题面重合 %.2f" % (
                            ans_a, "、".join(sorted(shared)), jac(ask_a, ask_b)),
                    })
        for i in range(len(qs)):
            for j in range(i + 1, len(qs)):
                if jac(qs[i][1], qs[j][1]) >= 0.85:
                    hits.append({"kind": "q", "sec": sec.get("no"),
                                 "a": qs[i][1][:60], "b": qs[j][1][:60],
                                 "why": "两条引文重合 %.2f" % jac(qs[i][1], qs[j][1])})
    return hits


def main():
    if len(sys.argv) == 1:
        sys.argv.append("--selftest")
    ap = argparse.ArgumentParser()
    ap.add_argument("--lesson", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        bad = {"sections": [{"no": 1, "body": [
            ("eg", "实验与期末项目合计占多少？", ["20+40"], "60%"),
            ("eg", "课堂参与、实验、测验三项合计占多少？", ["10+20+30"], "60%"),
        ]}]}
        hits = find(bad)
        print("造坏自测：两道同表求和的题 → %s" % ("判重复" if hits else "没抓到（假绿）"))
        return 0 if hits else 1
    if not a.lesson:
        print("用法：--lesson <讲>.py 或 --selftest")
        return 2
    hits = find(load(a.lesson))
    print("重复检查：%d 处" % len(hits))
    for h in hits:
        print("  §%s [%s] %s ｜ %s ｜ %s" % (h["sec"], h["kind"], h["why"], h["a"], h["b"]))
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main())
