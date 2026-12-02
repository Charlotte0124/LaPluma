# -*- coding: utf-8 -*-
"""按钮/浮层冲突的行为回归（2026-11-19，用户第 8 条）。

为什么不是扫代码：全屏→点导航、弹窗→点导航这类冲突，静态扫描看不出来，必须真点。
本脚本自己起一个 --no-window 服务，用 Playwright(Edge) 真点三组，任一组失败退出 1。
"""
from __future__ import annotations

import glob
import os
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PORT = 8896
BASE = "http://127.0.0.1:%d" % PORT
PDF = "DEMO/01_讲义/D01_一份讲义是怎么出来的_讲义.pdf"


def _edge_path() -> str:
    r"""本机 Edge 可能装在 EdgeCore\<版本>\ 下（Playwright 的 channel=msedge 只认标准路径）。"""
    for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if os.path.isfile(c):
            return c
    for c in sorted(glob.glob(r"C:\Program Files (x86)\Microsoft\EdgeCore\*\msedge.exe"), reverse=True):
        if os.path.isfile(c):
            return c
    return ""


def wait_up(secs=25.0) -> bool:
    end = time.time() + secs
    while time.time() < end:
        try:
            urllib.request.urlopen(BASE + "/api/bootstrap", timeout=2).read()
            return True
        except Exception:  # noqa: BLE001
            time.sleep(0.3)
    return False


def main() -> int:
    py = subprocess.Popen([sys.executable, "-X", "utf8", os.path.join(ROOT, "ui", "server.py"),
                           # 2026-11-21 用户：「可以不要一直弹出浏览器吗」。--no-window 只是不起
                           #   自绘窗口，服务端仍会 webbrowser.open 叫系统浏览器 —— 每跑一次这条判据
                           #   就在用户浏览器里多一个标签页。必须同时给 --no-browser。
                           "--no-window", "--no-browser", "--port", str(PORT)],
                          cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    rows = []
    try:
        if not wait_up():
            print("[红] 服务没起来")
            return 1
        with sync_playwright() as p:
            _edge = _edge_path()
            br = (p.chromium.launch(executable_path=_edge, headless=True) if _edge
                  else p.chromium.launch(channel="msedge", headless=True))
            for label, action in (
                ("全屏 → 点导航", "fullscreen_nav"),
                ("全屏 → Esc", "fullscreen_esc"),
                ("阅读 → 返回课程", "read_back"),
            ):
                pg = br.new_page(viewport={"width": 1440, "height": 900})
                # 强制走「满屏浮层」兜底路径：无头环境允许原生全屏时 Esc 由浏览器处理，测不到页面逻辑
                pg.add_init_script("Element.prototype.requestFullscreen = () => Promise.reject(new Error('headless-deny'))")
                # 2026-11-21：从 networkidle 改成 domcontentloaded。软件启动后会 POST /api/config
                #   （界面偏好写回本机配置），那一下等它「网络彻底空闲」会偶发卡满 30 秒；
                #   这里要验的是弹窗/全屏/返回的行为，不是网络是否归零，下面固定等 3.2s 足够。
                pg.goto(BASE + "/?dbg=1&win=1&course=DEMO&pdf=" + urllib.request.quote(PDF, safe="") + "&code=DEMO",
                        wait_until="domcontentloaded", timeout=20000)
                pg.wait_for_timeout(3200)
                # CI 是全新配置：首次配置浮层会挡住按钮；模块里的 closeVeil 不是 window 属性，直接摘类
                pg.evaluate("try{ var v=document.querySelector('#veil'); if(v){v.classList.remove('on','closing');} }catch(e){}")
                pg.wait_for_timeout(300)
                if action == "fullscreen_nav":
                    pg.click("#btnFs"); pg.wait_for_timeout(500)
                    pg.evaluate("document.querySelector('#nav a[data-page=\"courses\"]').click()")
                    pg.wait_for_timeout(600)
                    ok = (pg.evaluate("document.querySelector('#page-courses').classList.contains('on')")
                          and not pg.evaluate("document.body.classList.contains('fs-read')")
                          and not pg.evaluate("document.querySelector('#page-read .read-card').classList.contains('fs')"))
                elif action == "fullscreen_esc":
                    pg.click("#btnFs"); pg.wait_for_timeout(500)
                    pg.keyboard.press("Escape"); pg.wait_for_timeout(600)
                    ok = (not pg.evaluate("document.body.classList.contains('fs-read')")
                          and not pg.evaluate("document.querySelector('#page-read .read-card').classList.contains('fs')"))
                else:
                    # 2026-11-21 用户第九条：阅读页那条「← 课程」去掉了（顶栏导航本来就能回），
                    #   所以这里改成点顶栏「课程」——要验的仍然是「阅读页能不能干净地退出去」。
                    pg.evaluate("document.querySelector('#nav a[data-page=\"courses\"]').click()")
                    pg.wait_for_timeout(500)
                    ok = pg.evaluate("document.querySelector('#page-courses').classList.contains('on')")
                rows.append(ok)
                print("[%s] %s" % ("绿" if ok else "红", label))
                pg.close()
            br.close()
    finally:
        py.terminate()
        try:
            py.wait(timeout=8)
        except Exception:  # noqa: BLE001
            py.kill()
    bad = sum(1 for x in rows if not x)
    print("结论：%d/%d" % (len(rows) - bad, len(rows)))
    return 0 if rows and bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())