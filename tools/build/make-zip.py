# -*- coding: utf-8 -*-
"""从 git HEAD 造「文件夹版」发布包（v1.9.18）。

    python tools/build/make-zip.py --version 1.9.18 [--out dist/LaPluma-1.9.18.zip]

只打包进 Git 的文件：真课件、courses.local.json、_logs、_trash、out 都不会进去
（它们本来就在 .gitignore 里）。feed/latest.json 也从包里剔除——它是给更新检查读的，
由 make-feed.py 单独生成并提交；剔掉它，改清单不会改变发布包的 sha256。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
EXCLUDE = {"feed/latest.json"}
NEED = ("ui/server.py", "一键启动.ps1", "启动羽毛笔.cmd", "paths.py", "upgrade.py")
COURSE_MARKERS = {"01_讲义", "_lessons", "00_原件", "06_笔记"}


def private_course_dirs(names) -> list:
    """包里除 DEMO 外的课程目录（2026-11-29：真实课程的空 .gitkeep 就是这么进了每个发布包）。"""
    tops = set()
    for n in names:
        parts = n.replace("\\", "/").split("/")
        if len(parts) >= 2 and parts[0] != "DEMO" and any(p in COURSE_MARKERS for p in parts[1:]):
            tops.add(parts[0])
    return sorted(tops)


def selftest() -> int:
    probe = "CS" + "340"      # 拼出来，免得这个判据自己把真名写进公开仓
    bad = private_course_dirs(["DEMO/01_讲义/.gitkeep", probe + "/01_讲义/.gitkeep", "docs/x.png"])
    good = private_course_dirs(["DEMO/01_讲义/.gitkeep", "docs/x.png", "ui/server.py"])
    ok = bad == [probe] and good == []
    print(("  [绿] " if ok else "  [红] ") + "非 DEMO 课程目录：坏例=%r 好例=%r" % (bad, good))
    print("自测：%s" % ("全按预期（会红）" if ok else "不符合预期"))
    return 0 if ok else 1


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="造文件夹版发布包")
    ap.add_argument("--version", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.version:
        print("缺 --version", file=sys.stderr)
        return 2
    ver = a.version.lstrip("vV")
    out = os.path.abspath(a.out or os.path.join(ROOT, "dist", "LaPluma-%s.zip" % ver))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = tempfile.mktemp(suffix=".zip")
    r = subprocess.run(["git", "-C", ROOT, "archive", "--format=zip",
                        "-o", tmp, "HEAD"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("git archive 失败：%s" % (r.stderr or r.stdout), file=sys.stderr)
        return 2
    try:
        with zipfile.ZipFile(tmp) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                if info.filename in EXCLUDE:
                    continue
                zout.writestr(info, zin.read(info.filename))
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass

    # 回查：版本、启动脚本、关键文件都在，用户数据一个都不在
    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        bad = []
        for need in NEED:
            if need not in names:
                bad.append("缺 %s" % need)
        for deny in ("courses.local.json", "_logs/", "_trash/", "out/"):
            if any(n == deny or n.startswith(deny) for n in names):
                bad.append("混进用户数据 %s" % deny)
        if "feed/latest.json" in names:
            bad.append("feed/latest.json 应剔除（改清单不该改变发布包 sha256）")
        extra = private_course_dirs(names)
        if extra:
            bad.append("包里有非 DEMO 课程目录：%s（解压后会出现在课程列表里）" % "、".join(extra))
        if bad:
            for b in bad:
                print("[红] " + b, file=sys.stderr)
            return 1
        txt = z.read("ui/server.py").decode("utf-8", "replace")
        if 'VERSION = "%s"' % ver not in txt:
            print("[红] 包里的 ui/server.py 版本不是 %s" % ver, file=sys.stderr)
            return 1
    data = open(out, "rb").read()
    print("已写 %s（%.1f MB，%d 个文件）" % (out, len(data) / 1048576, len(names)))
    print("  sha256 %s" % hashlib.sha256(data).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
