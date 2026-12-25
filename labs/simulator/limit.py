"""运行一条命令，超过给定的秒数就停掉它。会停不下来的仿真都用它来跑。

    python3 -B limit.py 3 vvp -n build/loop.vvp
"""
import subprocess
import sys

seconds, cmd = float(sys.argv[1]), sys.argv[2:]
try:
    sys.exit(subprocess.run(cmd, stdin=subprocess.DEVNULL, timeout=seconds).returncode)
except subprocess.TimeoutExpired:
    print(f"停不下来：{seconds:g} 秒还没有结束，已经停掉", flush=True)
    sys.exit(124)
