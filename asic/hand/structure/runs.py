"""要跑很久的几份，录在 rec/ 里。用法见 ../lib/record.py 开头。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from record import Recorder  # noqa: E402

LIB = ["../lib/cellnet.py", "../lib/judge.py", "toolside.py"]
R = Recorder(__file__, {
    **{f"tool_{s}": (f"工具一方：{s} 的每份 RTL 各综合几百次", [f"python3 -B compare.py tool {s}"], [*LIB, f"rtl/{g}.sv"])
       for s, g in (("sbox", "sbox_*"), ("sbox2", "sbox2_*"), ("crc8", "crc32_*8*"), ("crc32", "crc32_*32*"), ("mod3", "mod3_*"), ("tick", "tick_*"))},
    "tool_check": ("CRC 检查器：换基以前和以后，十一种写法各综合几百次", ["python3 -B crc.py checkers"], [*LIB, "crc.py", "rtl/crc_check_*.sv"]),
    "back": ("打磨过的网表写成式子，再交给工具", ["python3 -B back.py"], [*LIB, "back.py", "../llm/read.py", *(f"nets/{s}/*.v" for s in ("sbox", "crc8", "crc32", "mod3", "tick", "decoder"))]),
    "twins": ("处理器里多余的触发器", ["python3 -B twins.py core_trap"], ["twins.py"]),
    "flips": ("触发器改存反码", ["python3 -B polish.py flips"], ["polish.py", "polish.cpp"]),
    "lump": ("同一份网表，有没有 improve_placement", ["python3 -B lump.py"], ["lump.py", "rtl/sbox_table.sv", "../lib/pnr.py"]),
    "exact": ("最小面积证明过的 839 族小函数，交给 ABC", ["python3 -B exact.py abc"], ["exact.cpp", "exact.py", "toolside.py"]),
    "table16": ("四个输入的小函数，穷举到 16 格", ["python3 -B exact.py table 16"], ["exact.cpp", "exact.py"]),
    **{f"layout_{s}": (f"{s}：各方网表布完线以后", [f"python3 -B layout.py show {s}", f"python3 -B layout.py check {s}"], ["layout.py", f"nets/{s}/*.v", "../lib/pnr.py", "../lib/signoff.py"]) for s in ("sbox", "crc32", "tick")},
    "glitch": ("布完线的几块各用多少电，毛刺也算", ["python3 -B glitch.py"], ["glitch.py", "layout.py", "data/layout_sbox.json", "data/layout_crc32.json", "../../power/cellsim.py"]),
})

if __name__ == "__main__":
    R.main()
