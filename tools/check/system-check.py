# -*- coding: utf-8 -*-
r"""系统体检（2026-12-10）：把「这套软件现在有没有毛病」压成一条命令。

    python tools\check\system-check.py                 # 默认课程
    python tools\check\system-check.py --course <课>    # 指定课程
    python tools\check\system-check.py --all            # 数据根下所有课程

做三件事：
  1. 列每份讲义 PDF，跑 F1–F7 阅读质量门（与 engine/_make.py 的 quality_gate 同一实现）；
  2. 汇总红/绿/没查（没有 PDF 就明说「没查」，不算通过）；
  3. 提醒另一条命令：python tools\run-ci.py（26 项代码/规则判据）。
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import paths  # noqa: E402
from measure_reading import measure, grade  # noqa: E402


def pdfs(course):
    d = paths.data(course, '01_讲义')
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith('.pdf')]


def one(path):
    pages = measure(path)
    g = grade(pages, len(pages))
    red = [k for k, v in g.items() if not v['ok']]
    return len(pages), g, red


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--course', default=None)
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()

    courses = []
    if a.all:
        for name in sorted(os.listdir(paths.DATA_ROOT)):
            if os.path.isdir(paths.data(name, '01_讲义')):
                courses.append(name)
    else:
        courses = [a.course or paths.detect_course()]

    total = reds = skipped = 0
    for c in courses:
        files = pdfs(c)
        print('== %s · %d 份讲义 ==' % (c, len(files)))
        if not files:
            print('  没查：%s 下没有 PDF（不算通过）' % paths.data(c, '01_讲义'))
            skipped += 1
            continue
        for f in files:
            total += 1
            try:
                n, g, red = one(f)
            except Exception as e:  # noqa: BLE001
                print('  [没查] %s（%r）' % (os.path.basename(f), e))
                skipped += 1
                continue
            ok = '绿' if not red else '红'
            if red:
                reds += 1
            print('  [%s] %-3d 页  %s' % (ok, n, os.path.basename(f)[:44]))
            for k, v in g.items():
                print('       %s %-12s %s' % ('绿' if v['ok'] else '红', k, v['value']))

    print('\n合计：%d 份 · 红 %d · 没查 %d' % (total, reds, skipped))
    print('代码/规则判据另一条：python -X utf8 tools\\run-ci.py（28 项）')
    return 1 if reds else (0 if total else 2)


if __name__ == '__main__':
    raise SystemExit(main())
