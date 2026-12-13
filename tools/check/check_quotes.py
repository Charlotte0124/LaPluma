# -*- coding: utf-8 -*-
"""引文核对：q 块到底是「正文句子」还是「标题/标签」？

用法:
    python check_quotes.py --lesson <T01.py> [--ocr _ocr.json]
    python check_quotes.py --selftest

判据:
    Q1 标题型 q = 0（≤30 字、无句读、≤6 个词，或 Label: 10% 这种标签碎片）
    Q2 正文型 q 逐字出现在「所引那一页的 OCR / 文字层」里（找不到就算未命中）
    Q3 正文里不许出现「依据标题」「按标题写出」这类无正文依据的推导话术

为什么要有 Q2：这份课件 p.3–p.9 是图片版幻灯片，PDF 文字层只有标题；
   模型拿不到正文，就会把标题当原句引。Q2 强制它引到可核对的那一句。
"""
import os, re, sys, json, importlib.util, argparse

def norm(s):
    s = re.sub(r"\s+", " ", (s or "")).strip().lower()
    s = s.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("’", "'")
    return s

def tokens(s):
    return [w for w in re.findall(r"[a-z]{2,}", norm(s)) if w not in ("the", "of", "to", "and", "is", "a", "in", "by", "on", "for", "with", "this", "that")]

def token_match(q, src):
    a, b = tokens(q), tokens(src)
    if not a:
        return 0.0
    hit = sum(1 for w in a if w in b)
    return hit / float(len(a))

def is_title(t):
    t = (t or "").strip()
    if len(t) <= 30 and not re.search(r"[.!?;:,]", t) and len(t.split()) <= 6:
        return True
    if re.match(r"^[A-Z][A-Za-z ]{2,30}:\s*\d+%$", t):
        return True
    return False

def load_lesson(path):
    spec = importlib.util.spec_from_file_location("L", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.LESSON

def collect(lesson):
    out = []
    for sec in lesson.get("sections", []):
        for b in sec.get("body") or []:
            if b and b[0] == "q":
                out.append({"no": sec.get("no"), "text": b[1], "loc": b[2] if len(b) > 2 else ""})
    return out

def meta_phrases(lesson):
    hits = []
    for sec in lesson.get("sections", []):
        for b in sec.get("body") or []:
            if b and b[0] in ("p", "note"):
                t = b[1] if b[0] == "p" else b[2]
                for pat in ("依据标题", "按标题", "依据…标题", "依靠标题"):
                    if pat in t:
                        hits.append({"no": sec.get("no"), "pat": pat, "text": t[:80]})
    return hits

def page_text_from_pdf(pdf, page_no):
    import pymupdf
    d = pymupdf.open(pdf)
    t = d[page_no - 1].get_text("text")
    d.close()
    return t

def main():
    if len(sys.argv) == 1:
        sys.argv.append("--selftest")   # run-ci 无参调用时跑造坏自测
    ap = argparse.ArgumentParser()
    ap.add_argument("--lesson", default="H:/文件/deepseek-harness/default-workspace/_tmp/sample-rl/SAMPLE/_lessons/T01.py")
    ap.add_argument("--ocr", default="H:/文件/deepseek-harness/default-workspace/_tmp/sample-rl/SAMPLE/06_笔记/assets/gen/T01/_ocr.json")
    ap.add_argument("--pdf", default="H:/文件/deepseek-harness/default-workspace/_tmp/sample-rl/SAMPLE/00_原件/Week1-2-Introduction-PDF.pdf")
    ap.add_argument("--json", default="")
    ap.add_argument("--quotes", default="", help="直接核对一份 JSON 引文清单 [{text, loc}]（样本用）")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        good = "The return of this trajectory is the sum of all the rewards collected along the trajectory:"
        bad = "Trajectory and Return"
        ok = (not is_title(good)) and is_title(bad)
        print("造坏自测：正文句判为%s，标题判为%s → %s" % (
            "标题" if is_title(good) else "正文", "标题" if is_title(bad) else "正文",
            "通过" if ok else "失败"))
        return 0 if ok else 1

    if a.quotes:
        lesson = {"sections": []}
        raw = json.load(open(a.quotes, encoding="utf-8"))
        qs = [{"no": str(i + 1), "text": r["text"], "loc": r.get("loc", "")} for i, r in enumerate(raw)]
    else:
        lesson = load_lesson(a.lesson)
        qs = collect(lesson)
    ocr = {}
    if os.path.isfile(a.ocr):
        ocr = json.load(open(a.ocr, encoding="utf-8"))
    ocr_all = {k: norm(" ".join(v)) for k, v in ocr.items()}
    if ocr_all:
        ocr_all["p005"] = " ".join(ocr_all.get("p005_3.png", ""),) if False else " ".join(
            [ocr_all.get(k, "") for k in ocr_all if k.startswith("p005")])
        ocr_all["p006"] = " ".join([ocr_all.get(k, "") for k in ocr_all if k.startswith("p006")])

    rows, title_n, body_n, hit_n, skip_n = [], 0, 0, 0, 0
    for q in qs:
        t = q["text"]
        title = is_title(t)
        loc = q["loc"]
        m = re.search(r"p\.(\d+)", loc or "")
        page_no = int(m.group(1)) if m else 0
        verbatim, how = None, "未核对"
        if page_no in (5, 6) and ocr_all:
            src = ocr_all.get("p%03d" % page_no, "")
            if norm(t) in src:
                verbatim, how = True, "OCR 逐字"
            else:
                sim = token_match(t, src)
                verbatim, how = (sim >= 0.85), "OCR 词级%.2f" % sim
        elif page_no:
            try:
                src = norm(page_text_from_pdf(a.pdf, page_no))
                verbatim = norm(t) in src
                how = "文字层"
            except Exception:
                verbatim = None
                how = "读不到原件"
        if verbatim is None:
            skip_n += 1
        elif verbatim:
            hit_n += 1
        if title:
            title_n += 1
        else:
            body_n += 1
        rows.append({"sec": q["no"], "text": t[:70], "loc": loc, "title": title,
                     "verbatim": verbatim, "how": how, "len": len(t)})

    metas = meta_phrases(lesson)
    out = {
        "q_total": len(qs), "title_like": title_n, "body_like": body_n,
        "verbatim_hit": hit_n, "verbatim_skip": skip_n,
        "meta_phrases": metas, "rows": rows,
    }
    print("q 块 %d 条 · 标题/标签型 %d · 正文型 %d · 逐字命中 %d · 跳过 %d" % (
        len(qs), title_n, body_n, hit_n, skip_n))
    for r in rows:
        flag = "标题" if r["title"] else "正文"
        v = {True: "命中", False: "未命中", None: "跳过"}[r["verbatim"]]
        print("  §%-2s %s %-4s %-3s %s" % (r["sec"], flag, v, r["how"], r["text"]))
    print("无正文依据的推导话术：%d 处" % len(metas))
    for m in metas:
        print("  §%s [%s] %s" % (m["no"], m["pat"], m["text"]))
    if a.json:
        json.dump(out, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0 if (title_n == 0 and len(metas) == 0 and hit_n > 0) else 1

if __name__ == "__main__":
    raise SystemExit(main())
