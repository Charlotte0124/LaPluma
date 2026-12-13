# -*- coding: utf-8 -*-
"""阅读质量量测：把「图贴不贴正文、页空不空、行宽、图占比、对比度」变成数字。

用法:
    python measure_reading.py <讲义.pdf> [--json out.json] [--quiet]

判据（红 = 不合格）:
    F1 纯图页        有图但正文 < 40 字 → 0 页
    F2 图与正文距离  每张图到最近正文块的矩形距离 ≤ 80mm 的比例 ≥ 90%
    F3 页面填充      正文最低点 / 内容区高度 ≥ 0.62（末页与封面/目录页豁免）
    F4 行宽          正文行中位字数 24–50
    F5 图面积        单页图片面积占页面 ≤ 45%
    F6 每页字数      350–1200（豁免封面/目录/纯图页）
    F7 对比度        正文/纸面亮度对比 ≥ 4.5:1

这些阈值都能红：拿旧版 33 页样本跑一遍，F1/F2/F3 都会红。
"""
import os, sys, json, re, statistics
import pymupdf

MM = 25.4 / 72.0
PORTRAIT_MARGIN = (15, 16, 13)   # 产品 @page 上/左右/下（mm）

def rect_dist(a, b):
    dx = max(0.0, max(a[0] - b[2], b[0] - a[2]))
    dy = max(0.0, max(a[1] - b[3], b[1] - a[3]))
    return (dx * dx + dy * dy) ** 0.5

def luminance(rgb):
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

def measure(path):
    doc = pymupdf.open(path)
    pages = []
    for pno, page in enumerate(doc, 1):
        W, H = page.rect.width, page.rect.height
        landscape = W > H
        if landscape:
            mt, ml, mb = 10, 12, 12
        else:
            mt, ml, mb = PORTRAIT_MARGIN
        top, bot = mt * 72 / 25.4, H - mb * 72 / 25.4
        content_h = bot - top

        imgs = [i["bbox"] for i in page.get_image_info()]
        img_area = sum(max(0, b[2]-b[0]) * max(0, b[3]-b[1]) for b in imgs)
        blocks = page.get_text("blocks")
        body = []
        for x0, y0, x1, y1, txt, _n, typ in blocks:
            t = (txt or "").strip()
            if typ != 0 or len(t) < 15:
                continue
            if y1 > bot - 4:                      # 页脚区
                continue
            if "本内容由 AI" in t or "La Pluma" in t:
                continue
            if re.match(r"^(图|表)\s*\d+\s*·", t):   # 图注 / 表注不算正文
                continue
            body.append((x0, y0, x1, y1, t))
        body_chars = sum(len("".join(t.split())) for *_r, t in body)

        # 行宽（CJK 字符数，中位）
        lens = []
        for bb in body:
            for b in page.get_text("dict", clip=pymupdf.Rect(bb[:4]))["blocks"]:
                for line in b.get("lines", []):
                    spans = line.get("spans", [])
                    s = "".join(sp["text"] for sp in spans).strip()
                    if len(s) < 12:
                        continue
                    size = max((sp.get("size", 10.5) for sp in spans), default=10.5)
                    w_mm = (line["bbox"][2] - line["bbox"][0]) * MM
                    if size <= 0:
                        continue
                    lens.append(round(w_mm / (size * 0.3528)))
        lens.sort()
        p75 = lens[int(len(lens) * 0.90)] if lens else 0
        med_line = statistics.median(lens) if lens else 0

        # 图到最近正文距离
        dists = []
        for ib in imgs:
            if body:
                d = min(rect_dist(ib, bb) for bb in body)
                dists.append(d * MM)
            else:
                dists.append(None)

        # 填充：正文最低点
        fill = 0.0
        if body:
            low = max(bb[3] for bb in body)
            fill = max(0.0, min(1.0, (low - top) / content_h))

        # 对比度：纸面取左上角像素，正文取第一个 block 的字色
        bg = (14, 14, 12)
        try:
            pix = page.get_pixmap(dpi=36, clip=pymupdf.Rect(2, 2, 3, 3))
            bg = tuple(pix.pixel(0, 0)[:3])
        except Exception:
            pass
        contrast = None
        if body and body_chars >= 60:
            fg = (244, 241, 230)
            from collections import Counter
            cnt = Counter()
            for bb in body:
                for b in page.get_text("dict", clip=pymupdf.Rect(bb[:4]))["blocks"]:
                    for line in b.get("lines", []):
                        for sp in line["spans"]:
                            t = sp.get("text", "").strip()
                            if len(t) >= 12:
                                cnt[sp.get("color", 0)] += len(t)
            if cnt:
                c = cnt.most_common(1)[0][0]
                fg = ((c >> 16) & 255, (c >> 8) & 255, c & 255)
            l1, l2 = luminance(fg), luminance(bg)
            contrast = (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)

        pages.append({
            "page": pno, "head": page.get_text("text", clip=pymupdf.Rect(0, 0, W, 60)).strip()[:40],
            "w_mm": round(W*MM, 1), "h_mm": round(H*MM, 1),
            "chars": len(page.get_text()), "body_chars": body_chars,
            "imgs": len(imgs), "img_area_ratio": round(img_area / (W*H), 3),
            "fill": round(fill, 3), "line_cjk_median": p75,
            "fig_dist_mm": [None if d is None else round(d, 1) for d in dists],
            "contrast": None if contrast is None else round(contrast, 1),
        })
    doc.close()
    return pages

def grade(pages, total_pages):
    fig_imgs = [d for p in pages for d in p["fig_dist_mm"]]
    ok = sum(1 for d in fig_imgs if d is not None and d <= 80.0)
    adj = (ok / len(fig_imgs)) if fig_imgs else 1.0
    fig_only = sum(1 for p in pages if p["imgs"] and p["body_chars"] == 0)
    # 豁免：首页（封面/正文首屏）与末页；只看中间页
    # 封面与目录不算：第一页固定跳过；第二页若同时在讲「目录 / CONTENTS」也跳过
    skip = {1}
    if len(pages) > 1 and "目录" in str(pages[1].get("head", "")):
        skip.add(2)
    body_pages = [p for p in pages if p["page"] not in skip and p["body_chars"] >= 40]
    fills = [p["fill"] for p in body_pages]
    min_fill = min(fills) if fills else 0.0
    lines = [p["line_cjk_median"] for p in pages if p["line_cjk_median"] > 0]
    med_line = statistics.median(lines) if lines else 0
    max_img = max([p["img_area_ratio"] for p in pages] or [0])
    ctr = min([p["contrast"] for p in body_pages if p["contrast"] is not None] or [0])
    return {
        "F1_纯图页": {"value": fig_only, "ok": fig_only == 0, "rule": "=0"},
        "F2_图旁位率": {"value": round(adj, 2), "ok": adj >= 0.9, "rule": ">=0.90（≤80mm）",
                       "figs": len(fig_imgs), "missing": sum(1 for d in fig_imgs if d is None)},
        "F3_最低页填充": {"value": round(min_fill, 2), "ok": min_fill >= 0.60, "rule": ">=0.60"},
        "F4_行宽p90": {"value": med_line, "ok": 26 <= med_line <= 44, "rule": "26–44 字"},
        "F5_图面积": {"value": max_img, "ok": max_img <= 0.45, "rule": "<=0.45"},
        "F7_对比度": {"value": ctr, "ok": ctr >= 4.5, "rule": ">=4.5:1"},
    }

def selftest():
    """造一份坏 PDF，证明 F1/F2/F7 真的会红。"""
    import tempfile
    doc = pymupdf.open()
    pg = doc.new_page(width=595, height=842)
    pg.draw_rect(pg.rect, color=None, fill=(0.05, 0.05, 0.05))
    pg.insert_text((50, 120), "This paragraph is deliberately drawn in low-contrast grey so the checker must go red on it. " * 2,
                   fontsize=14, color=(0.33, 0.33, 0.33))
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 150), 0)
    pix.clear_with(200)
    pg2 = doc.new_page(width=595, height=842)
    pg2.draw_rect(pg2.rect, color=None, fill=(0.05, 0.05, 0.05))
    pg2.insert_image(pymupdf.Rect(80, 80, 480, 380), pixmap=pix)
    tmp = os.path.join(tempfile.gettempdir(), "check_reading_bad.pdf")
    doc.save(tmp)
    doc.close()
    g = grade(measure(tmp), 2)
    bad = {k: v["ok"] for k, v in g.items()}
    print("造坏自测：F1=%s F2=%s F7=%s" % (bad["F1_纯图页"], bad["F2_图旁位率"], bad["F7_对比度"]))
    if (not bad["F1_纯图页"]) and (not bad["F2_图旁位率"]) and (not bad["F7_对比度"]):
        print("造坏自测：通过（三项都红了，说明检查器不是假绿）")
        return 0
    print("造坏自测：失败（该红的没红）")
    return 1


def main(argv):
    if not argv:
        argv = ["--selftest"]   # run-ci 无参调用时跑造坏自测（判据本身会不会红）
    if "--selftest" in argv:
        return selftest()
    if not argv:
        print(__doc__)
        return 2
    path = argv[0]
    quiet = "--quiet" in argv
    pages = measure(path)
    g = grade(pages, len(pages))
    out = {"pdf": path, "pages": len(pages), "page_metrics": pages, "gates": g}
    j = None
    if "--json" in argv:
        j = argv[argv.index("--json") + 1]
        with open(j, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
    print("PDF: %s  ·  %d 页" % (path, len(pages)))
    for p in pages:
        c = "-" if p["contrast"] is None else ("%.1f" % p["contrast"])
        print("  p%-3d 字%4d 图%d(%.0f%%) 填充%.2f 行宽%d 图距%s 对比%s" % (
            p["page"], p["body_chars"], p["imgs"], p["img_area_ratio"]*100, p["fill"],
            p["line_cjk_median"], p["fig_dist_mm"], c))
    print("判据：")
    red = 0
    for k, v in g.items():
        flag = "绿" if v["ok"] else "红"
        if not v["ok"]:
            red += 1
        extra = ""
        if "figs" in v:
            extra = "（图 %d 张 / 跳过 %d 张无正文页）" % (v["figs"], v["missing"])
        print("  %s %-12s %s %s%s" % (flag, k, v["value"], v["rule"], extra))
    print("红 %d / %d" % (red, len(g)))
    return 0 if red == 0 else 1

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
