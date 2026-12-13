# -*- coding: utf-8 -*-
"""薄包装：run-ci 用。真正的量测在 measure_reading.py（--selftest 造坏）。"""
import sys
from measure_reading import main
raise SystemExit(main(sys.argv[1:] or ["--selftest"]))
