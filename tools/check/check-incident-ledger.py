# -*- coding: utf-8 -*-
r"""事故台账检查（2026-12-10）：用户纠正过的事，必须绑一条会红的判据。

    python tools\check\check-incident-ledger.py
    python tools\check\check-incident-ledger.py --selftest

判据：
  L1 台账每一行都写了判据（check-*.py 或 quality_gate()/keep_materials()），脚本要真实存在；
  L2 每一行都有造坏件（写“—”/“无”不行），且 AGENTS.md 指向本台账。
为什么：模型不会真的“记住”上一次对话；能防复发的只有“文件 + 判据 + CI”。
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LEDGER = os.path.join(ROOT, 'docs', '质量', '事故台账.md')
AGENTS = os.path.join(ROOT, 'AGENTS.md')
JUDGE_RE = re.compile(r'(check-[a-z0-9-]+\.py|quality_gate\(\)|keep_materials\(\))')


def rows(text):
    out = []
    for line in text.splitlines():
        if not line.strip().startswith('| E'):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if len(cells) >= 7:
            out.append(cells)
    return out


def check(text, root=ROOT):
    bad = []
    for cells in rows(text):
        no, judge, fixture = cells[0], cells[5], cells[6]
        refs = JUDGE_RE.findall(judge)
        if not refs:
            bad.append('%s 没有判据' % no)
            continue
        for s in refs:
            if s.endswith('.py') and not os.path.isfile(os.path.join(root, 'tools', 'check', s)):
                bad.append('%s 指的 %s 不存在' % (no, s))
        if fixture in ('—', '-', '无', ''):
            bad.append('%s 没有造坏件' % no)
    if not rows(text):
        bad.append('台账是空的（等于没有记忆）')
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        good = ('| E01 | 2026-01-01 | 坏 | 根因 | I1 | check-reading.py F1 | 纯图页 PDF | 修 |\n')
        bad = ('| E02 | 2026-01-01 | 坏 | 根因 | I1 | 下次注意 | — | 修 |\n')
        ok_good = not check(good)
        ok_bad = bool(check(bad))
        print('造坏自测：合规行 %s，缺判据行 %s' % ('通过' if ok_good else '误报',
                                                '判红' if ok_bad else '假绿'))
        return 0 if (ok_good and ok_bad) else 1
    if not os.path.isfile(LEDGER):
        print('没查：台账不存在（%s）' % LEDGER)
        return 2
    text = open(LEDGER, encoding='utf-8').read()
    bad = check(text)
    agents = open(AGENTS, encoding='utf-8').read() if os.path.isfile(AGENTS) else ''
    if '事故台账' not in agents:
        bad.append('AGENTS.md 没有指向事故台账（开工看不到 = 没记住）')
    print('事故台账：%d 行' % len(rows(text)))
    for b in bad:
        print('  红 ' + b)
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
