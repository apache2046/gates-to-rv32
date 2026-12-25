"""把 designs.txt 里的一个设计综合成 sky130 的门级网表，打印网表的路径（没有变就用上次的）。make sta-… 用它。"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

r = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "asic.py"), "synth", sys.argv[1], "--table", str(HERE / "designs.txt"), "--where"], capture_output=True, text=True, env=tool_env())
if r.returncode:
    sys.exit(r.stdout + r.stderr)
print(ROOT / r.stdout.strip())
