# -*- coding: utf-8 -*-
"""拍 32-阅读并排对照.png：1280 宽、2 倍缩放、整页。
用相对路径（本文件所在目录），换机器也能跑。需要 playwright + Edge。
"""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
SRC = HERE / "原型-32-阅读并排对照.html"
OUT = HERE.parent / "32-阅读并排对照.png"


async def main():
    async with async_playwright() as p:
        br = await p.chromium.launch(channel="msedge", headless=True)
        pg = await br.new_page(viewport={"width": 1280, "height": 1000}, device_scale_factor=2)
        await pg.goto(SRC.as_uri())
        await pg.wait_for_load_state("networkidle")
        await pg.wait_for_timeout(600)
        print("css height", await pg.evaluate("document.documentElement.scrollHeight"))
        await pg.screenshot(path=str(OUT), full_page=True)
        await br.close()
    print("ok", OUT, OUT.stat().st_size)


asyncio.run(main())
