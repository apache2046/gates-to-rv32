#!/usr/bin/env python3
"""跑一条应当失败的命令：它真的失败了，这里就返回 0；它居然通过了，返回 1。录“故意弄错”的结果时用。

    python3 must_fail.py rf_check.py sim handplace_rf_raw
"""
import subprocess
import sys
from pathlib import Path

r = subprocess.run([sys.executable, "-B", *sys.argv[1:]], cwd=Path(__file__).resolve().parent, stdin=subprocess.DEVNULL)
sys.stdout.flush()
if r.returncode == 0:
    print("FAIL  这条命令应当失败，它却通过了")
sys.exit(r.returncode == 0)
