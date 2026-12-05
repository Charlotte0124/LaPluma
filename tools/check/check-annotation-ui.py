# -*- coding: utf-8 -*-
r"""注释卡真窗口回归：自由拖动 / 复位 / ×、侧栏卡拖进笔记、窗口缩放与压力测试。

为什么单起一条（2026-12-03 用户）：
  「图1的卡片该是悬浮窗 可以自由拖动…那个 x 关闭的按钮也不管用」
  「增加图2的地方可以拖动图3的卡片的到笔记页…转换后的笔记索引原文是指向原文的 归类为引用」
  「是否有压力测试过注释笔记…极端情况下 UI 崩坏？新的 UI 要适配软件窗口」
静态判据只能证明锚点在，量不出「拖完还在不在屏幕里」「× 按了会不会弹回」。
所以这里起真窗口，用 CDP 发鼠标事件，用 Win32 改窗口尺寸，再用 DOM 量卡片矩形。

判据：
  A1 打开 D02 → 注释页有卡片
  A2 浮动卡按住头拖动，位移跟手
  A3 拖到视口右下，整张卡仍完整可见（不越界）
  A4 软件窗口缩小后，卡片重新夹边、宽度不溢出
  A5 点 × 后 900ms 内不弹回（悬停防重开）
  A6 关掉再点同一张卡，位置复位到词旁
  A7 侧栏卡片拖到「笔记」页签 → 生成引用笔记（q=术语，p=首次出现页，kind=ann）
  A8 引用笔记可回查：悬停/点击后 PDF 里出现高亮
  A9 240 张注释卡 + 260px 侧栏：不横向溢出、卡片都在栏内
  A10 超长术语 / 1300 字解释：浮窗不越界，正文可滚动
  A11 窄窗口（780×620）下浮窗仍完整
  A12 1300 字引用笔记保存后列表不横向溢出

用法：
    python tools\check\check-annotation-ui.py
    python tools\check\check-annotation-ui.py --keep
退出码：0 全绿；1 有红；2 没查（缺 playwright / 起不来窗口）。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pprint
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
GREEN, RED, YELLOW = [], [], []


def ok(name, detail):
    GREEN.append(name)
    print("[绿] " + name + " — " + detail)


def bad(name, detail):
    RED.append(name)
    print("[红] " + name + " — " + detail)


def skip(name, detail):
    YELLOW.append(name)
    print("[没查] " + name + " — " + detail)


def load_harness():
    p = HERE / "check-window-real.py"
    spec = importlib.util.spec_from_file_location("pluma_wr", str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_stress(home: Path):
    """造一门 40 页 / 240 个术语的压力课：词、解释都远超正常长度。"""
    import pymupdf
    course = home / "TSTRESS"
    (course / "_lessons").mkdir(parents=True, exist_ok=True)
    (course / "01_讲义").mkdir(parents=True, exist_ok=True)
    rows = []
    doc = pymupdf.open()
    per_page, pages_n = 6, 40
    k = 0
    for pg in range(pages_n):
        page = doc.new_page(width=420, height=595)
        y = 46
        for _ in range(per_page):
            i = k
            k += 1
            # 压力 PDF 用 ASCII 术语 + Helvetica：pdf.js 的文字层能稳定抽出来；
            # 中文解释只进术语表 / 卡片，不进 PDF（避免内置 CJK 字体在 pdf.js 里没有 Unicode 映射）。
            if i == 0:
                zh = "VeryLongTerm" + "A" * 24
                en = "LongEnglish" + "B" * 18
                note = "这是一个超长解释。" + ("用于压力测试的正文，" * 130)
                fs = 6.2
            else:
                zh = "Term%03d" % i
                en = "En%03d" % i
                note = "第 %d 条解释：这条注释用来把侧栏撑到 240 张卡。" % i
                fs = 9
            rows.append((zh, en, "本讲 §%d" % (i % 9 + 1), note))
            page.insert_text((30, y), zh + "(" + en + ")", fontname="helv", fontsize=fs)
            y += 42
    pdf = course / "01_讲义" / "T01_压力样例_讲义.pdf"
    doc.save(str(pdf))
    doc.close()
    lesson = {
        "code": "TSTRESS", "no": "T01", "zh": "压力样例", "en": "Stress Sample",
        "lang": "zh", "sections": (),
        "glossary": {"no": "9", "zh": "术语表", "en": "Glossary", "lec": "",
                     "rows": tuple(rows)},
    }
    src = "# -*- coding: utf-8 -*-\nLESSON = " + pprint.pformat(lesson, width=120, sort_dicts=False) + "\n"
    (course / "_lessons" / "T01.py").write_text(src, encoding="utf-8")
    return course, pdf


def ui_prepare(page):
    page.evaluate("""() => {
      const st = document.createElement('style');
      st.textContent = '#veil{pointer-events:none !important}';
      document.head.appendChild(st);
      const kill = () => {
        const v = document.getElementById('veil');
        if (v && v.classList.contains('on')) v.classList.remove('on');
      };
      kill(); setInterval(kill, 350);
    }""")


def open_course_pdf(page, code, name_part):
    page.evaluate("document.getElementById('veil').classList.remove('on')")
    page.click("a[data-page='courses']")
    page.wait_for_selector(".course", timeout=25000)
    page.locator(".course").filter(has_text=code).first.click()
    page.wait_for_selector("#drFiles .f", timeout=25000)
    page.locator("#drFiles .f").filter(has_text=name_part).first.click()
    page.wait_for_function("document.querySelectorAll('#pdftext span').length > 3", timeout=45000)
    page.wait_for_timeout(500)


def rect(page, sel):
    return page.evaluate("""(sel) => {
      const e = document.querySelector(sel);
      if (!e) return null;
      const r = e.getBoundingClientRect();
      return {l:r.left, t:r.top, r:r.right, b:r.bottom, w:r.width, h:r.height,
              vw:innerWidth, vh:innerHeight,
              sw:e.scrollWidth, sh:e.scrollHeight, cw:e.clientWidth, ch:e.clientHeight};
    }""", sel)


def inside(r, m=7.0):
    return (r and r["l"] >= m and r["t"] >= m and r["r"] <= r["vw"] - m + 0.5
            and r["b"] <= r["vh"] - m + 0.5)


def drag(page, x1, y1, x2, y2, steps=10):
    page.mouse.move(x1, y1)
    page.mouse.down()
    page.mouse.move(x2, y2, steps=steps)
    page.mouse.up()
    page.wait_for_timeout(120)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:  # noqa: BLE001
        print("[没查] 装不上 playwright：%r" % (e,))
        return 2

    wr = load_harness()
    home = wr.make_home()
    build_stress(home)
    port, cdp = wr.free_port(), wr.free_port()
    env = dict(os.environ)
    env["PLUMA_HOME"] = str(home)
    env["PLUMA_TEST_DATA"] = str(home)
    env["PLUMA_TEST_CDP"] = str(cdp)
    env["PLUMA_DISABLE_KEY"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    log = open(str(home / "app.log"), "wb")
    proc = subprocess.Popen([sys.executable, str(HERE / "_win_launch.py"),
                             "--port", str(port), "--no-browser"],
                            cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        if not wr.wait_http("http://127.0.0.1:%d/api/bootstrap" % port, 90):
            print("[没查] 窗口起不来（看 %s）" % (home / "app.log"))
            return 2
        hwnd = 0
        end = time.time() + 30
        while time.time() < end and not hwnd:
            hwnd = wr.find_hwnd(proc.pid)
            time.sleep(0.4)
        if not hwnd:
            print("[没查] 找不到窗口句柄")
            return 2
        wr.ensure_window(hwnd)
        if not wr.wait_http("http://127.0.0.1:%d/json/version" % cdp, 60):
            print("[没查] CDP 端口没开（%d）" % cdp)
            return 2

        with sync_playwright() as p:
            br = p.chromium.connect_over_cdp("http://127.0.0.1:%d" % cdp)
            page = None
            end = time.time() + 40
            while time.time() < end and page is None:
                for ctx in br.contexts:
                    for pg in ctx.pages:
                        if "win=1" in pg.url:
                            page = pg
                if page is None:
                    time.sleep(0.4)
            if page is None:
                print("[没查] CDP 连上了但没有 win=1 页面")
                return 2
            ui_prepare(page)
            page.wait_for_selector("#tbar:not([hidden])", timeout=25000)

            # ---------- A1 打开注释页 ----------
            try:
                open_course_pdf(page, "TDEMO", "D02")
                page.click("#tabAnn")
                page.wait_for_selector("#annList .acard", timeout=25000)
                n = page.locator("#annList .acard").count()
                term0 = page.locator("#annList .acard .t b").first.inner_text()
                page0 = page.locator("#annList .acard").first.get_attribute("data-p")
                if n > 0:
                    ok("A1 注释页", "D02 有 %d 张注释卡；第一张「%s」P.%s" % (n, term0, page0))
                else:
                    bad("A1 注释页", "一张卡都没有")
            except Exception as e:  # noqa: BLE001
                bad("A1 注释页", "没打开：%r" % (e,))
                return finish()

            # ---------- A2 自由拖动 ----------
            try:
                page.locator("#annList .acard").first.click()
                page.wait_for_selector("#annPop", timeout=10000)
                page.wait_for_timeout(180)
                r0 = rect(page, "#annPop")
                ah = page.locator("#annPop .ah").bounding_box()
                drag(page, ah["x"] + ah["width"] / 2, ah["y"] + ah["height"] / 2,
                     ah["x"] + ah["width"] / 2 + 90, ah["y"] + ah["height"] / 2 + 50)
                r1 = rect(page, "#annPop")
                dx, dy = r1["l"] - r0["l"], r1["t"] - r0["t"]
                if abs(dx - 90) <= 6 and abs(dy - 50) <= 6:
                    ok("A2 自由拖动", "按住卡头拖 (+90,+50) → 实测 (%+.1f,%+.1f)" % (dx, dy))
                else:
                    bad("A2 自由拖动", "拖了 (+90,+50)，卡片只动 (%+.1f,%+.1f)" % (dx, dy))
            except Exception as e:  # noqa: BLE001
                bad("A2 自由拖动", "没验成：%r" % (e,))

            # ---------- A3 拖到右下仍完整 ----------
            try:
                ah = page.locator("#annPop .ah").bounding_box()
                drag(page, ah["x"] + 30, ah["y"] + ah["height"] / 2,
                     page.evaluate("innerWidth") - 10, page.evaluate("innerHeight") - 10)
                r = rect(page, "#annPop")
                if inside(r):
                    ok("A3 拖到右下", "卡片 %dx%d，四边都在视口内（l=%.0f t=%.0f r=%.0f b=%.0f）"
                       % (r["w"], r["h"], r["l"], r["t"], r["r"], r["b"]))
                else:
                    bad("A3 拖到右下", "越界：%r（视口 %dx%d）" % (r, r["vw"], r["vh"]))
            except Exception as e:  # noqa: BLE001
                bad("A3 拖到右下", "没验成：%r" % (e,))

            # ---------- A4 窗口缩小 ----------
            try:
                wr.place_window(hwnd, 900, 700)
                page.wait_for_timeout(1200)
                r = rect(page, "#annPop")
                wide = page.evaluate("innerWidth")
                if inside(r) and r["w"] <= r["vw"] - 15:
                    ok("A4 窗口缩小", "窗口缩到 900×700 物理 px（页面 %d 宽）：卡片 %dx%d 仍完整"
                       % (wide, r["w"], r["h"]))
                else:
                    bad("A4 窗口缩小", "卡片没夹回：%r（页面 %d）" % (r, wide))
            except Exception as e:  # noqa: BLE001
                bad("A4 窗口缩小", "没验成：%r" % (e,))

            # ---------- A5 × 关闭不弹回 ----------
            try:
                page.locator("#annPop .x").click()
                page.wait_for_timeout(900)
                gone = page.evaluate("!document.querySelector('#annPop')")
                if gone:
                    ok("A5 × 关闭", "点 × 后 900ms 卡片仍在关闭状态（悬停没有把它弹回来）")
                else:
                    bad("A5 × 关闭", "点 × 后卡片又出现了")
            except Exception as e:  # noqa: BLE001
                bad("A5 × 关闭", "没验成：%r" % (e,))

            # ---------- A6 重开复位 ----------
            try:
                wr.place_window(hwnd, 1266, 842)
                page.wait_for_timeout(1000)
                page.locator("#annList .acard").first.click()
                page.wait_for_selector("#annPop", timeout=10000)
                page.wait_for_timeout(200)
                r = rect(page, "#annPop")
                # 复位 = 回到第一次打开时的词旁位置；窗口已还原，容差 2px。
                if abs(r["l"] - r0["l"]) <= 2 and abs(r["t"] - r0["t"]) <= 2:
                    ok("A6 重开复位", "再次点开回到 (%.0f,%.0f)，与首次一致" % (r["l"], r["t"]))
                else:
                    bad("A6 重开复位", "首次 (%.0f,%.0f)，重开 (%.0f,%.0f)" % (r0["l"], r0["t"], r["l"], r["t"]))
            except Exception as e:  # noqa: BLE001
                bad("A6 重开复位", "没验成：%r" % (e,))

            # ---------- A7 侧栏卡拖进笔记 ----------
            try:
                page.locator("#annPop .x").click()
                page.wait_for_timeout(250)
                page.click("#tabAnn")
                page.wait_for_timeout(250)
                card = page.locator("#annList .acard").first
                cb = card.bounding_box()
                tb = page.locator("#tabNotes").bounding_box()
                drag(page, cb["x"] + cb["width"] / 2, cb["y"] + cb["height"] / 2,
                     tb["x"] + tb["width"] / 2, tb["y"] + tb["height"] / 2, steps=14)
                page.wait_for_selector("#noteCompose:not([hidden])", timeout=12000)
                q = page.locator("#npQuote").inner_text().strip()
                pg = page.locator("#npPage").inner_text().strip()
                kind = page.locator("#npKind").inner_text().strip()
                body = page.locator("#npText").input_value()
                if term0 and q == term0 and pg == "p." + page0 and "引用" in kind and body:
                    ok("A7 拖进笔记", "生成引用笔记：q=「%s」%s，kind=「%s」，正文 %d 字" % (q, pg, kind, len(body)))
                else:
                    bad("A7 拖进笔记", "q=%r pg=%r kind=%r body=%d（期望 q=%r p.%s）"
                        % (q, pg, kind, len(body), term0, page0))
                page.click("#npSave")
                page.wait_for_timeout(700)
                nitem = page.locator("#nlist .nitem.ann").first
                if page.locator("#nlist .nitem.ann").count():
                    tag = nitem.locator(".tag").inner_text().strip()
                    ptext = nitem.locator(".m b").inner_text().strip()
                    docrel = "TDEMO/01_讲义/D02_桃花源记_讲义.pdf"
                    j = page.evaluate("""async (doc) => {
                      const r = await fetch('/api/notes?code=TDEMO&doc=' + encodeURIComponent(doc));
                      return await r.json();
                    }""", docrel)
                    last = (j.get("notes") or [])[-1] if (j.get("notes") or []) else {}
                    if tag == "引用" and ptext == "p." + page0 and last.get("kind") == "ann" \
                            and last.get("q") == term0 and int(last.get("p") or 0) == int(page0):
                        ok("A7b 笔记落盘", "列表标签「%s」%s；服务端 kind=%s q=%r p=%s"
                           % (tag, ptext, last.get("kind"), last.get("q"), last.get("p")))
                    else:
                        bad("A7b 笔记落盘", "列表 tag=%r %r；服务端 %r" % (tag, ptext, last))
                else:
                    bad("A7b 笔记落盘", "保存后列表里没有 .nitem.ann")
            except Exception as e:  # noqa: BLE001
                bad("A7 拖进笔记", "没验成：%r" % (e,))

            # ---------- A8 引用笔记回查高亮 ----------
            try:
                item = page.locator("#nlist .nitem.ann").first
                item.click()
                page.wait_for_timeout(900)
                item.hover()
                page.wait_for_timeout(500)
                hl = page.evaluate("document.querySelectorAll('#pdfhl .hl').length")
                if hl > 0:
                    ok("A8 引用回查", "悬停引用笔记，PDF 里亮起 %d 块高亮" % hl)
                else:
                    bad("A8 引用回查", "悬停后 PDF 里没有高亮块")
            except Exception as e:  # noqa: BLE001
                bad("A8 引用回查", "没验成：%r" % (e,))

            # ---------- A9 240 张卡 + 260px 侧栏 ----------
            try:
                open_course_pdf(page, "TSTRESS", "T01")
                t_load = time.monotonic()
                page.click("#tabAnn")
                page.wait_for_function("document.querySelectorAll('#annList .acard').length >= 240", timeout=60000)
                load_ms = (time.monotonic() - t_load) * 1000
                n = page.locator("#annList .acard").count()
                # 直接量一次服务端这一讲的返回，作为「240 条都被认出来」的证据。
                stat = page.evaluate("""async () => {
                  const t = performance.now();
                  const j = await (await fetch('/api/annotations?code=TSTRESS&doc=' +
                    encodeURIComponent('TSTRESS/01_讲义/T01_压力样例_讲义.pdf'))).json();
                  return {ms: performance.now() - t, n: (j.items || []).length};
                }""")
                # 侧栏拖到 260
                # 右侧栏的拖手在左边缘：往右拖 = 收窄。拖 90px，让 300 收到底 260。
                g = page.locator('.side-grip[data-side="right"]').bounding_box()
                if g:
                    drag(page, g["x"] + g["width"] / 2, g["y"] + g["height"] / 2,
                         g["x"] + g["width"] / 2 + 90, g["y"] + g["height"] / 2, steps=10)
                    page.wait_for_timeout(700)
                lst = rect(page, "#annList")
                cards = page.evaluate("""() => {
                  const out = [];
                  for (const c of [...document.querySelectorAll('#annList .acard')].slice(0, 20)
                      .concat([...document.querySelectorAll('#annList .acard')].slice(-20))) {
                    const r = c.getBoundingClientRect();
                    out.push({l:r.left, r:r.right, w:r.width, h:r.height});
                  }
                  return out;
                }""")
                overflow = (lst["sw"] - lst["cw"]) if lst else 99
                outside = [c for c in cards if c["r"] > (lst["r"] + 1) or c["w"] <= 0 or c["h"] <= 0]
                if n == 240 and stat["n"] == 240 and overflow <= 1 and not outside and inside_side(page):
                    side_w = page.evaluate("document.querySelector('.side-col.right').getBoundingClientRect().width")
                    ok("A9 240 张卡", "列表 %d 张（首次打开 %.0fms，含服务端抽取+渲染）；服务端缓存后 %d 条（%.0fms）；"
                       "侧栏 %.0fpx，列表宽 %dpx，横向溢出 %dpx，抽查 40 张无越界"
                       % (n, load_ms, stat["n"], stat["ms"], side_w, lst["w"], overflow))
                else:
                    bad("A9 240 张卡", "卡 %d / 服务端 %d（%.0fms）；溢出 %dpx；越界 %d 张；侧栏宽 %r"
                        % (n, stat["n"], stat["ms"], overflow, len(outside), lst and lst["w"]))
            except Exception as e:  # noqa: BLE001
                bad("A9 240 张卡", "没验成：%r" % (e,))

            # ---------- A10 超长术语 / 长解释浮窗 ----------
            try:
                long_card = page.locator("#annList .acard").filter(has_text="VeryLongTerm").first
                long_card.click()
                page.wait_for_selector("#annPop", timeout=10000)
                page.wait_for_timeout(200)
                r = rect(page, "#annPop")
                ab = rect(page, "#annPop .ab")
                if inside(r) and r["w"] <= r["vw"] - 15 and r["h"] <= r["vh"] - 15 \
                        and ab["sw"] <= ab["cw"] + 1 and ab["sh"] > ab["ch"] + 10:
                    ok("A10 超长内容", "卡片 %dx%d（视口 %dx%d）；正文 %d>%d 可滚、无横向溢出"
                       % (r["w"], r["h"], r["vw"], r["vh"], ab["sh"], ab["ch"]))
                else:
                    bad("A10 超长内容", "卡片 %r；正文 %r" % (r, ab))
            except Exception as e:  # noqa: BLE001
                bad("A10 超长内容", "没验成：%r" % (e,))

            # ---------- A11 窄窗口 ----------
            try:
                wr.place_window(hwnd, 780, 620)
                page.wait_for_timeout(1200)
                r = rect(page, "#annPop")
                if inside(r) and r["w"] <= r["vw"] - 15 and r["h"] <= r["vh"] - 15:
                    ok("A11 窄窗口", "780×620 物理 px（页面 %d×%d）下卡片 %dx%d 仍完整"
                       % (r["vw"], r["vh"], r["w"], r["h"]))
                else:
                    bad("A11 窄窗口", "卡片越界：%r" % (r,))
            except Exception as e:  # noqa: BLE001
                bad("A11 窄窗口", "没验成：%r" % (e,))

            # ---------- A12 长正文存成引用笔记 ----------
            try:
                page.locator("#annPop .tonote").click()
                t_open = time.monotonic()
                page.wait_for_function("!document.getElementById('noteCompose').hidden", timeout=30000)
                open_ms = (time.monotonic() - t_open) * 1000
                page.wait_for_selector("#noteCompose:not([hidden])", timeout=5000)
                body_len = len(page.locator("#npText").input_value())
                page.click("#npSave")
                page.wait_for_timeout(800)
                lst = rect(page, "#nlist")
                item = page.locator("#nlist .nitem.ann").last
                txt = page.evaluate("""() => {
                  const e = document.querySelector('#nlist .nitem.ann:last-child');
                  return e ? (e.innerText || '').length : 0;
                }""")
                if body_len > 1000 and lst["sw"] <= lst["cw"] + 1 and txt > 1000:
                    ok("A12 长正文笔记", "正文 %d 字保存成功；列表显示 %d 字，横向溢出 %dpx（打开写作页 %.0fms）"
                       % (body_len, txt, lst["sw"] - lst["cw"], open_ms))
                else:
                    bad("A12 长正文笔记", "正文 %d 字；列表 %d 字；溢出 %dpx"
                        % (body_len, txt, lst["sw"] - lst["cw"]))
            except Exception as e:  # noqa: BLE001
                diag = page.evaluate("""() => ({
                  compose: document.getElementById('noteCompose') ? document.getElementById('noteCompose').hidden : 'no',
                  notes: document.getElementById('sideNotes') ? document.getElementById('sideNotes').hidden : 'no',
                  active: (document.querySelector('.stab.on') || {}).id,
                  pop: !!document.querySelector('#annPop'),
                  sideDock: localStorage.getItem('pluma.sideDock'),
                  sideOff: localStorage.getItem('pluma.sideOff'),
                  colHidden: document.querySelector('.side-col.right') ? document.querySelector('.side-col.right').hidden : 'no',
                  notesSlot: (() => { let e = document.getElementById('sideNotes'); while (e && !e.classList.contains('side-col')) e = e.parentElement; return e ? e.className : 'none'; })(),
                  toast: (document.getElementById('toast') || {}).innerText || '',
                  np: document.getElementById('npText') ? document.getElementById('npText').value.length : -1,
                  chain: (() => {
                    const out = [];
                    for (let e = document.getElementById('noteCompose'); e; e = e.parentElement) {
                      const cs = getComputedStyle(e);
                      const r = e.getBoundingClientRect();
                      out.push({id:e.id || e.className, hid:!!e.hidden, disp:cs.display,
                                vis:cs.visibility, w:Math.round(r.width), h:Math.round(r.height)});
                    }
                    return out;
                  })()
                })""")
                bad("A12 长正文笔记", "没验成：%r；现场 %r" % (e, diag))

            # ---------- A13 最小窗口点「存为笔记」不能开成隐形页 ----------
            try:
                # 先在当前宽度打开卡片，再把窗口压到系统允许的最小值，最后点卡片上的「存为笔记」。
                page.click("#tabAnn")
                page.wait_for_timeout(250)
                page.locator("#annList .acard").filter(has_text="VeryLongTerm").first.click()
                page.wait_for_selector("#annPop", timeout=10000)
                # 软件窗口有最小宽度（本机 780 物理 px / 页面 968px），再小会被系统夹回；
                # 这里就量最小窗口：注释页不能因为 980px 媒体规则又整列藏掉。
                wr.place_window(hwnd, 780, 620)
                page.wait_for_timeout(1200)
                page.locator("#annPop .tonote").click()
                page.wait_for_selector("#noteCompose:not([hidden])", timeout=15000)
                side = page.evaluate("""() => {
                  const e = document.querySelector('.side-col.right');
                  const n = document.getElementById('noteCompose');
                  const r = e ? e.getBoundingClientRect() : null;
                  const nr = n ? n.getBoundingClientRect() : null;
                  return {w: r ? r.width : 0, nw: nr ? nr.width : 0, vw: innerWidth,
                          force: document.body.classList.contains('side-force')};
                }""")
                if side["w"] >= 200 and side["nw"] > 0:
                    ok("A13 最小窗口存笔记", "页面 %dpx 宽：侧栏 %.0fpx，写作页 %.0fpx 可见"
                       % (side["vw"], side["w"], side["nw"]))
                else:
                    bad("A13 最小窗口存笔记", "写作页仍不可见：%r" % (side,))
            except Exception as e:  # noqa: BLE001
                bad("A13 最小窗口存笔记", "没验成：%r" % (e,))

            return finish()
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=8)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
        if not args.keep:
            import shutil
            shutil.rmtree(home, ignore_errors=True)
        else:
            print("临时数据根：%s" % home)


def inside_side(page):
    r = page.evaluate("""() => {
      const e = document.querySelector('.side-col.right');
      if (!e) return null;
      const r = e.getBoundingClientRect();
      return {w:r.width, r:r.right, vw:innerWidth};
    }""")
    return bool(r and 258 <= r["w"] <= 262 and r["r"] <= r["vw"] + 1)


def finish():
    print("结论：绿 %d / 红 %d / 没查 %d" % (len(GREEN), len(RED), len(YELLOW)))
    return 0 if not RED else 1


if __name__ == "__main__":
    sys.exit(main())
