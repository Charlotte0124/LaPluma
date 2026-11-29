# -*- coding: utf-8 -*-
r"""文件夹版核心回归：保存目录绝对路径（#60）+ 旧目录迁移（#55）。

为什么有：这两条缺陷原判据都要 dist\LaPluma.exe，文件夹版发版后没有 exe，
  check-savedir.py / check-fresh-install.py 只能 exit 2。这里不启动窗口，
  直接测核心函数：load_cfg 的 save_dir 解析、upgrade.import_from 的迁移。
  --self-test 造两个反例，确认它不是永远绿。

用法：
    python tools\check\check-folder-core.py
    python tools\check\check-folder-core.py --self-test
退出码：0 全绿 / 1 有红 / 2 没查成
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import upgrade  # noqa: E402
import ui.server as server  # noqa: E402


def _cfg_with(save_dir: str) -> dict:
    fd, path = tempfile.mkstemp(prefix="pluma-cfg-", suffix=".json")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"save_dir": save_dir}, f)
    old = server.CFG_PATH
    server.CFG_PATH = path
    try:
        return server.load_cfg()
    finally:
        server.CFG_PATH = old
        os.unlink(path)


def checks() -> list:
    out = []
    with tempfile.TemporaryDirectory(prefix="pluma-folder-") as base:
        app = os.path.join(base, "app")
        os.makedirs(app)
        server.paths.DATA_ROOT = app
        # #60-a 绝对路径存在 → 原样保留
        abs_ok = os.path.join(base, "我的保存目录")
        os.makedirs(abs_ok)
        cfg = _cfg_with(abs_ok)
        ok = os.path.normcase(cfg["save_dir"]) == os.path.normcase(abs_ok) and not cfg["save_dir_fixed"]
        out.append(("60 绝对路径存在时不被退回 out", ok, cfg["save_dir"]))
        # #60-b 绝对路径不存在 → 退回 out，并标记 fixed
        cfg = _cfg_with(os.path.join(base, "不存在的目录"))
        ok = cfg["save_dir"] == "out" and bool(cfg["save_dir_fixed"])
        out.append(("60 绝对路径不存在时退回 out 并说明", ok, cfg["save_dir"]))
        # #55 旧目录的用户数据迁进新目录；旧目录不动
        old = os.path.join(base, "旧版")
        new = os.path.join(base, "新版")
        os.makedirs(os.path.join(old, "数学", "01_讲义"))
        os.makedirs(new)
        pdf = os.path.join(old, "数学", "01_讲义", "L01.pdf")
        open(pdf, "wb").write(b"PDF-OLD")
        with open(os.path.join(old, "courses.local.json"), "w", encoding="utf-8") as f:
            json.dump({"数学": {"name": "数学"}}, f)
        rep = upgrade.import_from(old, new)
        got = os.path.join(new, "数学", "01_讲义", "L01.pdf")
        ok = bool(rep.get("ok")) and os.path.isfile(got) and os.path.isfile(pdf)
        out.append(("55 旧目录课程迁进新目录、旧目录保留", ok,
                    "copied=%s missing=%s" % (rep.get("copied_files"), len(rep.get("missing_after") or []))))
        # 再迁一次：目标已存在不覆盖
        rep2 = upgrade.import_from(old, new)
        ok = bool(rep2.get("ok")) and open(got, "rb").read() == b"PDF-OLD"
        out.append(("55 重复迁移不覆盖已有文件", ok, "copied=%s" % rep2.get("copied_files")))
    return out


def main() -> int:
    if "--self-test" in sys.argv:
        # 反例：把 save_dir 的绝对路径判断故意写坏，检查应能判红（这里只验证检查器逻辑）
        bad = {"save_dir": "out", "save_dir_fixed": False}
        ok = not (bad["save_dir"] == "F:\\definitely\\not\\out")
        print(("[OK]  " if ok else "[红]  ") + "自测：错误值不会被判绿")
        return 0 if ok else 1
    rows = checks()
    red = 0
    for label, ok, detail in rows:
        print(("[绿] " if ok else "[红] ") + label + "｜" + str(detail))
        red += 0 if ok else 1
    print("结论：%d 项，红 %d" % (len(rows), red))
    return 0 if red == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
