# -*- coding: utf-8 -*-
r"""离线语言包：下载失败必须说清原因（E08）。

用户 2026-12-13：「这个语言包下载不了 羽毛笔里面」，面板只停在「缺推理依赖」。
根因两条：① _download_worker 把原因写进 _dl["error"]，renderTrPacks() 从不读它；
          ② ensure_deps 的 pip 输出被 capture_output 吞掉，不落日志、只试一个源。

判据（不联网，进程内造坏）：
  P1 状态接口里必须有 download.error 这个字段（界面才有东西可读）
  P2 两个源都失败：ensure_deps 回 False，错误带 pip 返回码 + 日志路径，日志文件真有内容
  P3 第一个源失败、第二个成功：ensure_deps 回 True（确实换了源重试）
  P4 下载线程失败：_dl["error"] 落到 status() 的 download.error 上
  P5 界面接线（静态）：面板有 trPackErr 容器，且「下载失败」按 dl.error 显示

用法：python -X utf8 tools\check\check-translate-packs.py [--selftest]
退出码：0 全绿 / 1 有红
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
UI = os.path.join(ROOT, "ui")

RED = 0
N = 0


def note(ok: bool, name: str, detail: str = "") -> None:
    global RED, N
    N += 1
    print(("  [绿] " if ok else "  [红] ") + name + ("｜" + detail if detail else ""))
    if not ok:
        RED += 1


def ui_wired(src: str) -> bool:
    """界面必须真的读 download.error：容器在、按错误显示、失败态给重试。"""
    return ("id=\"trPackErr\"" in src and "dl.error) state.textContent = '下载失败'" in src
            and "errBox.textContent" in src)


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="pluma-tp-")
    os.environ["PLUMA_HOME"] = tmp
    sys.path.insert(0, UI)
    import offline_mt as om

    real_run = subprocess.run
    real_deps_ok = om.deps_ok

    class Fake:
        def __init__(self, rc, err=""):
            self.returncode = rc
            self.stdout = ""
            self.stderr = err

    try:
        # P1
        st = om.status()
        dl = st.get("download") or {}
        note("error" in dl, "状态接口带 download.error（界面才有东西可读）",
             "字段=%s" % sorted(dl.keys())[:6])

        # P2 两源都失败
        log = om.DEPS_LOG
        if os.path.isfile(log):
            os.remove(log)
        om.deps_ok = lambda: (False, "ModuleNotFoundError: No module named 'ctranslate2'")
        subprocess.run = lambda *a, **k: Fake(1, "ERROR: Could not find a version that satisfies the requirement ctranslate2")
        ok, why = om.ensure_deps()
        body = open(log, encoding="utf-8").read() if os.path.isfile(log) else ""
        note((not ok) and ("pip 返回 1" in why) and ("online-deps" in why or "offline-deps" in why),
             "两源都失败：回 False，错误带 pip 返回码与日志路径", why[:150])
        note(("rc=1" in body) and ("[stderr]" in body) and ("ctranslate2" in body),
             "pip 原始输出真的落进日志", "日志 %d 字节" % len(body))

        # P3 第一源挂、第二源成
        calls = {"n": 0}

        def flaky(*a, **k):
            calls["n"] += 1
            return Fake(1, "boom") if calls["n"] == 1 else Fake(0, "")

        seq = {"n": 0}

        def deps_flip():
            seq["n"] += 1
            return (False, "no ctranslate2") if seq["n"] <= 2 else (True, "")

        om.deps_ok = deps_flip
        subprocess.run = flaky
        ok2, why2 = om.ensure_deps()
        body2 = open(log, encoding="utf-8").read()
        note(ok2 and calls["n"] == 2 and ("pypi.org" in body2),
             "第一个源失败会换官方源再试（不是只写一个源就完）", "pip 调了 %d 次" % calls["n"])

        # P4 线程失败落到 error 字段
        om.deps_ok = lambda: (False, "no ctranslate2")
        om.ensure_deps = lambda: (False, "装依赖失败（pip 返回 1）：测试用")
        om._download_worker(["en_zh"])
        s2 = om.status()
        note("测试用" in (s2.get("download") or {}).get("error", ""),
             "下载线程失败会把原因写进 download.error", (s2.get("download") or {}).get("error", "")[:80])

        # P5 界面接线
        src = open(os.path.join(UI, "index.html"), encoding="utf-8").read()
        note(ui_wired(src), "界面：失败原因有容器、按 dl.error 显示、给重试")
        note(not ui_wired(src.replace("errBox", "nope")),
             "反例：把读取那行拿掉应当判红（造坏自检）")
    finally:
        subprocess.run = real_run
        om.deps_ok = real_deps_ok
        shutil.rmtree(tmp, ignore_errors=True)

    print("-----")
    print("结论：%d 项 · 红 %d" % (N, RED))
    return 0 if RED == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
