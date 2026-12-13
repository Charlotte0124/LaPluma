# -*- coding: utf-8 -*-
r"""run-ci.py — CI 与本地共用的判据批跑器（2026-12-05 立）

为什么有这条：
  2026-11-26 建的 .github/workflows/checks.yml 只挂了 4 条判据，其余 15 条只在
  .githooks/pre-commit 里跑——换一台机器、从网页或别的编辑器提交、或者推送前被绕过
  一下，那一批就一条都没跑；两套清单还会各改各的慢慢漂。现在清单只有这里一份：
  GitHub Actions 调 `python tools/run-ci.py`，本地也跑同一条命令。

不解决什么：
  · 真窗口 W1–W23（check-window-real）、注释卡真窗口（check-annotation-ui）、
    更新链路（check-update）要真窗口 / 联网，不在这里跑，仍是手动判据。
  · 本机词表不进仓库，CI 上 check-privacy 会自己打印「跳过」——跳过不等于通过，
    汇总里单独计数并写出来。

用法：
  python -X utf8 tools\run-ci.py              # 跑全套
  python -X utf8 tools\run-ci.py --list       # 只列清单
  python -X utf8 tools\run-ci.py --only check-stub-guard
  python -X utf8 tools\run-ci.py --selftest   # 造坏：确认「红」会传出来
退出码：0 全绿（黄不算红）/ 1 有红 / 2 用法错
"""
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKS = os.path.join(ROOT, "tools", "check")

# 清单只此一份。加判据 = 在这里加一行；CI 与本地同时生效。
# (脚本名, 说明)
JOBS = [
    ("check-stub-guard.py", "占位防护：导入占位不许当成品"),
    ("check-distribution.py", "分发只允许文件夹 + 启动器"),
    ("check-folder-core.py", "文件夹版核心：启动器 / 数据根"),
    ("check-draft-json.py", "模型返回 JSON 容错"),
    ("check-draft-chunks.py", "超长课件分块与表格"),
    ("check-dual-lang.py", "单本中英双版 / 合订本只中文 / 详细程度升级"),
    ("check-figure-pick.py", "课件图按重要性选"),
    ("check-talk-rules.py", "讲得不像模板 / 公式与符号 / 拼版页切图"),
    ("check-reading.py", "阅读质量：图旁位 / 纯图页 / 填充 / 行宽 / 对比（造坏自测）"),
    ("check-quotes.py", "引文核对：标题型 q / 正文句 / 依据标题话术（造坏自测）"),
    ("check-content-dupes.py", "同节例题/引文重复：换问法的同一条题（造坏自测）"),
    ("check-incident-ledger.py", "事故台账：每行都绑会红的判据 + AGENTS 指向"),
    ("check-citation-jump.py", "「课件 p.N」可跳回原件"),
    ("check-annotations.py", "讲义术语注释规则与接口"),
    ("check-lecture-rules.py", "讲义规矩：全英译名 / 原件图"),
    ("check-inline-js.py", "界面内联脚本语法"),
    ("check-window-layer.py", "文字层 / 成稿隐藏 / 干净启动器"),
    ("check-reading-tools.py", "阅读页 29 项"),
    ("check-criteria-doc.py", "判据总表不漏脚本 / W 编号"),
    ("check-rules-wired.py", "规矩与判据接线"),
    ("check-repo-clean.py", "产品仓只放代码"),
    ("check-shot-coverage.py", "功能总表 ↔ 截图覆盖表 ↔ 资产"),
    ("check-shot-light.py", "界面截图白天模式（全量）"),
    ("check-ui-conflicts.py", "同名 id / 重复接线 / 选择器冲突"),
    ("check-ui-preview.py", "界面改动先出图"),
    ("check-ui-random.py", "随机界面冒烟：3 套搭配（无 playwright 时自述跳过）"),
    ("check-readme-fresh.py", "主页版本 / 下载按钮 / 图时效"),
    ("check-privacy.py", "真实课程名不进公开文件"),
    ("check-translate-packs.py", "离线语言包：下载失败必须回显原因（E08）"),
]


def _run(script, extra=None):
    """跑一个脚本：返回 (状态, 秒数, 输出)。状态 = 绿 / 红 / 跳过。"""
    cmd = [sys.executable, "-X", "utf8", script] + list(extra or [])
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    t0 = time.time()
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    out = ((p.stdout or "") + (p.stderr or "")).rstrip()
    secs = time.time() - t0
    if p.returncode != 0:
        state = "红"
    elif "跳过" in out and "不等于通过" in out:
        # 判据自己声明「这一关没查」时不许记成绿。
        state = "跳过"
    else:
        state = "绿"
    return state, secs, out


def _tail(text, n=40):
    lines = text.splitlines()
    return "\n".join(lines[-n:])


def selftest():
    """造坏自测：命令非零必须判红、输出「跳过」必须判跳过、正常退出判绿。"""
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        ok = os.path.join(tmp, "ok.py")
        no = os.path.join(tmp, "no.py")
        skip = os.path.join(tmp, "skip.py")
        open(ok, "w", encoding="utf-8").write("print('green')\n")
        open(no, "w", encoding="utf-8").write("import sys\nprint('boom')\nsys.exit(1)\n")
        open(skip, "w", encoding="utf-8").write(
            "print('[隐私扫描] 跳过：没有词表。')\nprint('[隐私扫描] 这一关没查，不等于通过。')\n")
        for path, want in ((ok, "绿"), (no, "红"), (skip, "跳过")):
            got, _, out = _run(path)
            if got == want:
                print("[过] %s → %s" % (os.path.basename(path), got))
            else:
                bad += 1
                print("[失败] %s 判成 %s，应为 %s：%s" % (os.path.basename(path), got, want,
                                                       _tail(out, 5).replace("\n", " / ")))
    print("自测：3 项 · %s" % ("全按预期" if not bad else "失败 %d" % bad))
    return 0 if not bad else 1


def main():
    args = sys.argv[1:]
    if "--help" in args or "-h" in args:
        print(__doc__.strip())
        return 0
    if "--list" in args:
        for i, (name, note) in enumerate(JOBS, 1):
            print("%2d. %-26s %s" % (i, name, note))
        print("共 %d 项（不含真窗口 / 联网判据）" % len(JOBS))
        return 0
    if "--selftest" in args:
        return selftest()

    only = None
    if "--only" in args:
        i = args.index("--only")
        if i + 1 >= len(args):
            print("用法错：--only 后面要跟脚本名")
            return 2
        only = args[i + 1]
        if not any(only == j[0] for j in JOBS):
            print("用法错：清单里没有 %s（--list 看全部）" % only)
            return 2

    missing = [j[0] for j in JOBS if not os.path.isfile(os.path.join(CHECKS, j[0]))]
    if missing:
        for m in missing:
            print("[红] 清单里的脚本不存在：tools\\check\\" + m)
        print("结论：清单与文件对不上，先修清单")
        return 1

    jobs = [j for j in JOBS if only is None or j[0] == only]
    print("===== 判据批跑 · %d 项 · %s =====" % (len(jobs), "CI 全套" if only is None else only))
    results = []
    for idx, (name, note) in enumerate(jobs, 1):
        state, secs, out = _run(os.path.join(CHECKS, name))
        results.append((name, note, state, secs))
        print("[%s] %2d/%d %-26s %5.1fs  %s" % (state, idx, len(jobs), name, secs, note))
        if state == "红":
            print(_tail(out))
            print("  ↑ %s 的输出末尾" % name)
    red = [r for r in results if r[2] == "红"]
    skip = [r for r in results if r[2] == "跳过"]
    green = [r for r in results if r[2] == "绿"]
    total = sum(r[3] for r in results)
    print("-----")
    print("结论：%d 项 · 绿 %d · 红 %d · 跳过 %d · 合计 %.1fs"
          % (len(results), len(green), len(red), len(skip), total))
    for name, _, _, _ in skip:
        print("  [跳过] %s 自己声明没查（不算通过，要查得给它输入）" % name)
    if red:
        print("有红：%s" % "、".join(r[0] for r in red))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
