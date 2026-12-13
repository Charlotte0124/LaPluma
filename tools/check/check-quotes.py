# -*- coding: utf-8 -*-
"""薄包装：run-ci 用。真正的引文核对在 check_quotes.py（--selftest 造坏）。"""
import sys
from check_quotes import main
raise SystemExit(main())
