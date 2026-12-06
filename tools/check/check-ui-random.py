# -*- coding: utf-8 -*-
r"""随机界面冒烟：每个种子抽课程 / 档位 / 标签 / 搜索词 / 窗口宽度 / 阅读切换方向。

三档用法：
    python -X utf8 tools\check\check-ui-random.py                 # 默认 3 个随机种子
    python -X utf8 tools\check\check-ui-random.py --seeds 101,202  # 复现
    python -X utf8 tools\check\check-ui-random.py --seed 101       # 只跑一个

为什么有：固定脚本每次点同一处，可能只证明「那一处没坏」；这里每次换搭配。
失败时把打印的种子原样再跑一遍就能复现。

判据：
R1 三套搭配都能开首页、生成页、抽屉、阅读页
R2 每次至少覆盖一次「详细程度 + 了解更多 + 权重数字键入」
R3 每次至少覆盖一次「重新生成选档 → 放回生成列表」
R4 每次至少覆盖一次「阅读页中英切换」（有英文时）
"""
import asyncio, json, os, random, secrets, shutil, subprocess, sys, tempfile, time
from pathlib import Path
import urllib.request
try:
    from playwright.async_api import async_playwright
except ImportError:
    print("[跳过] 没装 playwright，随机界面冒烟没跑（不等于通过）")
    if "--strict" in sys.argv:
        print("[红] 推送前这一关必须真跑：pip install playwright && playwright install msedge")
        sys.exit(1)
    sys.exit(0)

ROOT = Path(__file__).resolve().parents[2]
PORT = 18800 + secrets.randbelow(80)


def setup():
    tmp = Path(tempfile.mkdtemp(prefix="pluma-rand-"))
    for code in ("DEMO", "DEMO2"):
        shutil.copytree(ROOT / "DEMO", tmp / code)
        src = tmp / code / "01_讲义" / "D01_一份讲义是怎么出来的_讲义.pdf"
        shutil.copy2(src, tmp / code / "01_讲义" / "D01_How a Handout Is Made_讲义_EN.pdf")
        (tmp / code / "00_原件").mkdir(exist_ok=True)
        shutil.copy2(src, tmp / code / "00_原件" / "D01_模拟课件.pdf")
    home = tmp / "home"; home.mkdir()
    (home / "api.json").write_text(json.dumps({"wizard_done": True, "model": "deepseek-flash",
                                               "api_key": "", "save_dir": "out"}), encoding="utf-8")
    return tmp, os.environ | {"PLUMA_DATA": str(tmp), "PLUMA_HOME": str(home)}


async def scenario(pg, seed, port):
    rnd = random.Random(seed)
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    await pg.goto("http://127.0.0.1:%d/" % port, wait_until="domcontentloaded", timeout=30000)
    await pg.wait_for_selector(".course", timeout=15000)
    await pg.wait_for_timeout(1400)
    for sel in ("#libSkip", "#libcNo"):
        try:
            await pg.click(sel, timeout=1200); break
        except Exception:
            pass
    await pg.wait_for_timeout(500)
    # R1 首页概览
    assert (await pg.locator("#dLatest").inner_text()).strip(), "首页「最近成品」是空的"
    assert (await pg.locator("#dModel").inner_text()).strip(), "首页「当前模型」是空的"

    # R2 生成页：随机档位 + 了解更多 + 权重数字键入
    await pg.click('a[data-page="generate"]')
    await pg.wait_for_timeout(300)
    detail = "detailed" if seed % 2 else "standard"
    await pg.click('#detailOpts [data-detail="%s"]' % detail)
    await pg.locator('[data-more="%s"]' % rnd.choice(["standard", "detailed"])).click()
    await pg.wait_for_selector("#dmOk", timeout=3000)
    await pg.click("#dmOk")
    await pg.click("#detSet")
    await pg.wait_for_selector("#wSave", timeout=3000)
    assert await pg.locator("#dlg [data-w]").count() == 8, "权重滑杆不是 8 个"
    assert await pg.locator("#dlg [data-wn]").count() == 8, "权重数字框不是 8 个"
    idx = rnd.randrange(8); val = rnd.randint(0, 100)
    await pg.locator("#dlg [data-wn]").nth(idx).fill(str(val))
    assert await pg.locator("#dlg [data-w]").nth(idx).input_value() == str(val), "数字与滑杆没同步"
    await pg.click("#wSave")

    # R3 抽屉：随机课程 / 标签 / 搜索 / 重新生成选档
    await pg.click('a[data-page="courses"]'); await pg.wait_for_timeout(200)
    cards = pg.locator(".course")
    demo = [i for i in range(await cards.count()) if "DEMO" in await cards.nth(i).inner_text()]
    assert demo, "没有 DEMO 课程"
    await cards.nth(demo[seed % len(demo)]).click()
    await pg.wait_for_timeout(400)
    await pg.click('#drLangs [data-dlang="%s"]' % ["zh", "en", "orig"][seed % 3])
    await pg.wait_for_timeout(150)
    await pg.fill("#drFind", rnd.choice(["D01", "D02", "桃花", "_EN", "讲义"]))
    await pg.wait_for_timeout(150); await pg.fill("#drFind", "")
    await pg.click('#drLangs [data-dlang="zh"]'); await pg.wait_for_timeout(200)
    await pg.locator("#drFiles [data-fregen]").first.click()
    await pg.wait_for_selector("#regenPick", timeout=3000)
    rd = "standard" if detail == "detailed" else "detailed"
    await pg.locator('[data-rmore="%s"]' % rd).click()
    await pg.wait_for_selector("#dmOk", timeout=3000)
    await pg.click("#dmOk")
    await pg.wait_for_selector("#regenPick", timeout=3000)
    await pg.click('#regenPick [data-rdetail="%s"]' % rd)
    await pg.click("#rGo"); await pg.wait_for_timeout(350)
    assert await pg.locator("#page-generate").is_visible(), "重新生成没回到生成页"
    assert ("详细" if rd == "detailed" else "标准") in await pg.locator("#btnGen").inner_text()

    # R4 阅读页：随机课程 / 中文成品 / 中英切换
    await pg.click('a[data-page="courses"]'); await pg.wait_for_timeout(200)
    cards = pg.locator(".course")
    demo = [i for i in range(await cards.count()) if "DEMO" in await cards.nth(i).inner_text()]
    await cards.nth(rnd.choice(demo)).click(); await pg.wait_for_timeout(400)
    start = "en" if seed % 4 >= 2 else "zh"
    await pg.click('#drLangs [data-dlang="%s"]' % start); await pg.wait_for_timeout(200)
    await pg.locator('#drFiles .f[data-lang="%s"]:not([data-name*="合订本"])' % start).first.click()
    await pg.wait_for_selector("#pdfcanvas", timeout=20000)
    await pg.wait_for_timeout(1400)
    if await pg.locator("#langSw").is_visible():
        other = "en" if start == "zh" else "zh"
        btn = pg.locator('#langSw [data-rlang="%s"]' % other)
        if await btn.is_enabled():
            before = await pg.locator("#rTitle").inner_text()
            await btn.click()
            want = "_EN.pdf" if other == "en" else "_讲义.pdf"
            ok = False
            for _ in range(15):
                await pg.wait_for_timeout(300)
                if (await pg.locator("#rTitle").inner_text()).endswith(want):
                    ok = True; break
            assert ok, "中英切换没有生效：%s -> %s" % (before, other)
        else:
            assert await btn.is_disabled(), "没有对应版本时按钮没有置灰"
    if errs:
        raise AssertionError("；".join(errs[:5]))
    return detail, rd


async def main():
    argv = sys.argv[1:]
    if "--seed" in argv:
        seeds = [int(argv[argv.index("--seed") + 1])]
    elif "--seeds" in argv:
        seeds = [int(x) for x in argv[argv.index("--seeds") + 1].split(",") if x.strip()]
    else:
        seeds = [1000 + secrets.randbelow(9000) for _ in range(3)]
    tmp, env = setup()
    rows = []
    try:
        async with async_playwright() as p:
            br = await p.chromium.launch(channel="msedge", headless=True)
            for i, seed in enumerate(seeds):
                # 每个种子一套独立服务 + 独立 context：不把上一套的会话、最近阅读、连接状态带过去
                port = PORT + i
                srv = subprocess.Popen([sys.executable, "-X", "utf8", str(ROOT / "ui" / "server.py"),
                                        "--no-window", "--no-browser", "--port", str(port)],
                                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       text=True, encoding="utf-8", errors="replace")
                try:
                    for _ in range(80):
                        try:
                            urllib.request.urlopen("http://127.0.0.1:%d/api/host" % port, timeout=1).read(); break
                        except Exception:
                            time.sleep(0.25)
                    ctx = await br.new_context(viewport={"width": 1180 if seed % 2 else 1360, "height": 820})
                    pg = await ctx.new_page()
                    try:
                        detail, rd = await scenario(pg, seed, port)
                    finally:
                        await ctx.close()
                finally:
                    srv.terminate()
                    try:
                        srv.communicate(timeout=5)
                    except Exception:
                        srv.kill()
                rows.append((seed, detail, rd))
                print("[绿] seed=%d 档位=%s 重新生成=%s" % (seed, detail, rd))
            await br.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("结论：随机冒烟 %d 套 · 全绿（种子：%s）" % (len(rows), ",".join(str(r[0]) for r in rows)))
    print("复现：python -X utf8 tools\\check\\check-ui-random.py --seeds %s" % ",".join(str(r[0]) for r in rows))


asyncio.run(main())
