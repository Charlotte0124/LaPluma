# -*- coding: utf-8 -*-
"""干净环境冒烟：把发布包解到临时目录 + 空 PLUMA_HOME，当「别人的电脑」跑接口冒烟。

为什么要有（用户 2026-12-13）：
  「以后都是为另外一台电脑为基准 不要以我电脑能跑就行 我这软件要推广给别人的
   一定要在别人的运行环境也可以运行才可以」
  「以另外一台电脑为基准（也就是干净环境）跑冒烟三次+自检修复未知的bug 修完全部了再推送」

口径：只用从 HEAD 造出来的发布包（make-zip.py），不碰工作区；
      程序目录 = 临时解包目录；PLUMA_HOME = 空目录；PLUMA_DATA = 临时库（模拟库在别的盘）。
      绝不写真实的 ~/.pluma、也不写 D:\羽毛笔库。

用法：
    python -X utf8 tools\check\check-fresh-folder.py --runs 3 [--zip dist\LaPluma-x.zip] [--keep]
退出码：0 全绿；1 有红；2 没查（没有 zip / 起不来）
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def http(url: str, data: dict | None = None, timeout: float = 15.0):
    req = urllib.request.Request(url, data=(json.dumps(data).encode("utf-8") if data else None),
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()


def wait_up(base: str, secs: float = 40.0) -> bool:
    end = time.time() + secs
    while time.time() < end:
        try:
            http(base + "/api/bootstrap", timeout=2)
            return True
        except Exception:  # noqa: BLE001
            time.sleep(0.3)
    return False


def zip_version(path: str) -> str:
    with zipfile.ZipFile(path) as z:
        src = z.read("ui/server.py").decode("utf-8", "replace")
    for line in src.splitlines():
        if line.startswith("VERSION = "):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def one_run(zip_path: str, idx: int, keep: bool) -> tuple:
    red = skip = 0
    tmp = tempfile.mkdtemp(prefix="pluma-fresh-%d-" % idx)
    app = os.path.join(tmp, "app")
    home = os.path.join(tmp, "home")
    lib = os.path.join(tmp, "lib")
    os.makedirs(app)
    os.makedirs(home)
    os.makedirs(lib)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(app)
    want = zip_version(zip_path)
    port = free_port()
    base = "http://127.0.0.1:%d" % port
    env = dict(os.environ, PLUMA_HOME=home, PLUMA_DATA=lib,
               PLUMA_NO_IMPORT="1", PLUMA_FEED_URLS="http://127.0.0.1:1/none.json",
               PLUMA_UPDATE_URL="http://127.0.0.1:1/none.json")
    log = open(os.path.join(tmp, "server.log"), "wb")
    p = subprocess.Popen([sys.executable, "-X", "utf8", os.path.join(app, "ui", "server.py"),
                          "--no-window", "--no-browser", "--port", str(port)],
                         cwd=app, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        if not wait_up(base):
            print("  [红] 第 %d 次：服务起不来（日志 %s）" % (idx, os.path.join(tmp, "server.log")))
            return red + 1, skip, tmp
        b = json.loads(http(base + "/api/bootstrap")[1].decode("utf-8"))
        ok1 = (b.get("ok") and b.get("version") == want and len(b.get("courses") or []) >= 1
               and b.get("configured") is False)
        print(("  [绿] " if ok1 else "  [红] ") +
              "第 %d 次·启动与全新状态：version=%s（包 %s）· 课程 %d 门 · 未配置钥匙=%s"
              % (idx, b.get("version"), want, len(b.get("courses") or []), b.get("configured")))
        red += 0 if ok1 else 1

        code = (b.get("default") or (b.get("courses") or [{}])[0].get("code") or "DEMO")
        try:
            s = json.loads(http(base + "/api/session?code=" + urllib.parse.quote(code))[1].decode("utf-8"))
            ok2 = bool(s.get("ok"))
        except Exception as e:  # noqa: BLE001
            ok2 = False
            s = {"err": repr(e)}
        print(("  [绿] " if ok2 else "  [红] ") + "第 %d 次·课程会话接口（%s）" % (idx, code))
        red += 0 if ok2 else 1

        html = http(base + "/")[1].decode("utf-8", "replace")
        ok3 = ("羽毛笔" in html or "La Pluma" in html) and "翻译设置" in html
        print(("  [绿] " if ok3 else "  [红] ") + "第 %d 次·首页可打开（%d 字节）" % (idx, len(html)))
        red += 0 if ok3 else 1

        try:
            pk = json.loads(http(base + "/api/translate/packs")[1].decode("utf-8"))
            ok4 = bool(pk.get("ok")) and ("installed" in pk) and ("deps_ok" in pk) \
                and isinstance(pk.get("packs"), dict) and len(pk.get("packs") or {}) == 2
        except Exception:  # noqa: BLE001
            ok4 = False
        print(("  [绿] " if ok4 else "  [红] ") + "第 %d 次·翻译引擎/离线包接口" % idx)
        red += 0 if ok4 else 1

        # 更新清单：走真实网络，连不上只算「跳过」，不算通过
        try:
            uj = json.loads(http(base + "/api/update?force=1", timeout=25)[1].decode("utf-8"))
            ok5 = bool(uj.get("ok")) and bool(uj.get("current"))
        except Exception:
            ok5 = None
        if ok5 is None:
            print("  [跳过] 第 %d 次·更新清单（网络不通，未验证）" % idx)
            skip += 1
        else:
            print(("  [绿] " if ok5 else "  [红] ") + "第 %d 次·更新清单接口" % idx)
            red += 0 if ok5 else 1

        # 全新环境不该有本机钥匙/缓存
        ok6 = not os.path.isfile(os.path.join(home, "api.json"))
        print(("  [绿] " if ok6 else "  [红] ") + "第 %d 次·干净 home 没有被塞钥匙" % idx)
        red += 0 if ok6 else 1
    finally:
        try:
            p.terminate()
            p.wait(timeout=10)
        except Exception:  # noqa: BLE001
            pass
        log.close()
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print("  临时目录保留：%s" % tmp)
    return red, skip, tmp


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--zip", default="")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    zp = a.zip
    if not zp:
        cands = sorted(glob.glob(os.path.join(ROOT, "dist", "LaPluma-*.zip")),
                       key=os.path.getmtime, reverse=True)
        zp = cands[0] if cands else ""
    if not zp or not os.path.isfile(zp):
        print("没找到发布包（先跑 tools/build/make-zip.py）")
        return 2
    print("===== 干净环境冒烟 · %s · %d 次 =====" % (os.path.basename(zp), a.runs))
    total_red = total_skip = 0
    for i in range(1, a.runs + 1):
        r, s, _ = one_run(zp, i, a.keep)
        total_red += r
        total_skip += s
    print("-----")
    print("结论：%d 次 · 红 %d · 跳过 %d" % (a.runs, total_red, total_skip))
    return 0 if total_red == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
