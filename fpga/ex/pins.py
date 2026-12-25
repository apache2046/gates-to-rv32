"""检查引脚约束：先和板子的表对，再真的布局布线一次，看它和顶层的端口对不对得上。

    python3 ex/pins.py ex/pins.pcf
"""
import re
import subprocess
import sys
from pathlib import Path

WANT = {"clk": "35", "uart_rx": "4", "uart_tx": "6", "led_r": "40", "led_g": "41", "led_b": "39"}


def main() -> int:
    text = Path(sys.argv[1]).read_text(encoding="utf-8")
    pins = dict(re.findall(r"^set_io +(\w+) +(\d+)", text, re.M))
    freq = re.search(r"^set_frequency +clk +([\d.]+)", text, re.M)
    wrong = sum(pins.get(k) != v for k, v in WANT.items()) + (not freq or float(freq[1]) != 12)
    if wrong or set(pins) != set(WANT):
        print(f"FAIL  还有 {max(wrong, 1)} 处和板子对不上")
        return 1
    net = "build/pins.json"
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv board/rtl/por.sv board/rtl/first.sv board/rtl/soc_stub.sv board/tops/icesugar.sv; synth_ice40 -device u -top icesugar -json {net}"], check=True)
    p = subprocess.run(["nextpnr-ice40", "--up5k", "--package", "sg48", "--json", net, "--pcf", sys.argv[1], "--quiet"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        print(p.stdout[-600:] + "\nFAIL  布局布线不接受这份约束")
        return 1
    print("PASS  七行都对，布局布线也通过了")
    return 0


if __name__ == "__main__":
    sys.exit(main())
