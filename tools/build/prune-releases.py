# -*- coding: utf-8 -*-
r"""prune-releases.py — Release 与 tag 只保留最新 N 个（2026-12-06 立）

为什么有这条：
  用户 2026-12-06 定「一个项目一个仓；旧版本只保留最新的三个」。
  公开仓的每个 Release 都带一份完整 zip，旧的留着没有用，还会把历史截图/旧代码一直摆在明面。
  所以要有一条能跑、能判红的命令，而不是靠记性去网页上删。

判据（默认只读，不改任何东西）：
  · Release 数 > N（默认 3）→ 列出该删的（最旧的那些）并退出 1
  · 有只剩 tag 没有 Release 的孤儿 tag → 一并列出并退出 1（tag 也要收敛）
  · 不超过 N → 退出 0

用法：
  python -X utf8 tools\build\prune-releases.py                 # 只看计划（= 判据）
  python -X utf8 tools\build\prune-releases.py --scan          # 删前隐私扫描要删的包（解压后跑 check-privacy）
  python -X utf8 tools\build\prune-releases.py --apply --scan  # 真删；删前把要删的包解压扫描（结果只报告不拦截）
  python -X utf8 tools\build\prune-releases.py --keep 5 --repo O/R
需要本机已登录 gh（gh auth status 绿）。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEFAULT_REPO = "Charlotte0124/LaPluma"


def gh(*args, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["gh"] + list(args), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def api(path: str, paginate: bool = True):
    cmd = ["api", path]
    if paginate:
        cmd.append("--paginate")
    r = gh(*cmd)
    if r.returncode != 0:
        raise SystemExit("gh api 失败：%s\n%s" % (path, (r.stderr or r.stdout).strip()))
    out = r.stdout.strip()
    if not out:
        return []
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        # --paginate 会把多页 JSON 数组拼接输出
        dec, idx, items = json.JSONDecoder(), 0, []
        while idx < len(out):
            while idx < len(out) and out[idx].isspace():
                idx += 1
            if idx >= len(out):
                break
            obj, end = dec.raw_decode(out, idx)
            items.extend(obj if isinstance(obj, list) else [obj])
            idx = end
        return items


def releases(repo: str) -> list:
    rs = api("repos/%s/releases" % repo)
    rs.sort(key=lambda r: r.get("created_at") or r.get("published_at") or "", reverse=True)
    return rs


def tags(repo: str) -> list:
    return api("repos/%s/tags" % repo)


def plan(repo: str, keep: int) -> tuple:
    rs = releases(repo)
    ts = tags(repo)
    kept, drop = rs[:keep], rs[keep:]
    kept_tags = {r.get("tag_name") for r in kept}
    orphans = [t["name"] for t in ts if t["name"] not in kept_tags]
    return kept, drop, orphans


def download_assets(release: dict, dest: str) -> list:
    got = []
    for a in release.get("assets") or []:
        url = a.get("url")
        out = os.path.join(dest, a.get("name") or "asset.bin")
        r = gh("api", url, "-H", "Accept: application/octet-stream", "--output", out)
        if r.returncode == 0 and os.path.isfile(out):
            got.append(out)
        else:
            print("  [黄] 资产下载失败：%s（%s）" % (a.get("name"), (r.stderr or "").strip()[:120]))
    return got


def privacy_scan(zips: list) -> int:
    """把 zip 解到临时目录，跑 check-privacy --paths；返回红数。"""
    bad = 0
    for z in zips:
        with tempfile.TemporaryDirectory(prefix="prune-scan-") as tmp:
            try:
                with zipfile.ZipFile(z) as zf:
                    zf.extractall(tmp)
            except zipfile.BadZipFile:
                print("  [黄] 不是 zip，跳过内容扫描：%s" % os.path.basename(z))
                continue
            r = subprocess.run([sys.executable, "-X", "utf8",
                                os.path.join(ROOT, "tools", "check", "check-privacy.py"),
                                "--paths", tmp],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            tail = (r.stdout or "").strip().splitlines()
            print("  [%s] %s：%s" % ("红" if r.returncode else "绿", os.path.basename(z),
                                     tail[-1] if tail else "（无输出）"))
            if r.returncode != 0:
                bad += 1
                for ln in tail:
                    if ln.startswith("[隐私扫描] 红") or ln.strip().startswith(("ui", "docs", "DEMO")):
                        print("      " + ln[:160])
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description="Release / tag 只保留最新 N 个")
    ap.add_argument("--repo", default=os.environ.get("PRUNE_REPO", DEFAULT_REPO))
    ap.add_argument("--keep", type=int, default=3)
    ap.add_argument("--scan", action="store_true", help="删前把要删的包解压跑隐私扫描")
    ap.add_argument("--apply", action="store_true", help="真删（默认只列计划）")
    a = ap.parse_args()
    if a.keep < 1:
        print("--keep 至少 1", file=sys.stderr)
        return 2

    kept, drop, orphans = plan(a.repo, a.keep)
    print("仓库 %s · Release %d 个（保留 %d）· tag %d 个" % (a.repo, len(kept) + len(drop), a.keep, len(tags(a.repo))))
    for r in kept:
        print("  [留] %-28s %s" % (r.get("tag_name"), (r.get("created_at") or "")[:10]))
    for r in drop:
        print("  [删] %-28s %s  (id=%s)" % (r.get("tag_name"), (r.get("created_at") or "")[:10], r.get("id")))
    for t in orphans:
        print("  [删 tag] %s（Release 删掉后一并删 tag）" % t)

    if not drop and not orphans:
        print("结论：不超过 %d 个版本，无需收敛" % a.keep)
        return 0
    if not a.apply:
        print("结论：%d 个 Release / %d 个孤儿 tag 该删（加 --apply 真删，加 --scan 先扫隐私）"
              % (len(drop), len(orphans)))
        return 1

    if drop:
        with tempfile.TemporaryDirectory(prefix="prune-dl-") as tmp:
            zips = []
            for r in drop:
                zips += download_assets(r, tmp)
            if zips and a.scan:
                red = privacy_scan(zips)
                print("  [扫描] %d 个包 · %s" % (len(zips), "有命中（%d 个包），删除本身就是在消除暴露" % red if red else "无命中"))

    ok = 0
    for r in drop:
        res = gh("api", "-X", "DELETE", "repos/%s/releases/%s" % (a.repo, r["id"]))
        if res.returncode == 0:
            ok += 1
            print("  已删 Release %s" % r.get("tag_name"))
        else:
            print("  [红] 删 Release %s 失败：%s" % (r.get("tag_name"), (res.stderr or "").strip()[:160]))
    for t in orphans:
        res = gh("api", "-X", "DELETE", "repos/%s/git/refs/tags/%s" % (a.repo, t))
        if res.returncode == 0:
            print("  已删 tag %s" % t)
        else:
            print("  [红] 删 tag %s 失败：%s" % (t, (res.stderr or "").strip()[:160]))
    kept2, drop2, orph2 = plan(a.repo, a.keep)
    print("结论：删了 %d 个 Release；现在 Release %d 个 · 该删 %d · 孤儿 tag %d"
          % (ok, len(kept2) + len(drop2), len(drop2), len(orph2)))
    return 0 if not drop2 and not orph2 else 1


if __name__ == "__main__":
    raise SystemExit(main())
