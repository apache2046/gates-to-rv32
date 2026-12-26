"""仿真自己画的那块复位小板：KiCad 的网表 -> SystemVerilog -> 测试台 reset/tb_reset.sv。

    python3 small.py                     用 reset/build/ 里刚画好的网表；没有就用 reset/out/ 里存着的
    python3 small.py --without R1        漏焊
    python3 small.py --swap D1.1 D1.2    灯焊反了
    python3 small.py --net 我的.net      自己用鼠标画的；位号要和书上的图一样，测试台靠它们找灯和按键
"""
import argparse
import subprocess
import sys
from pathlib import Path

from net import HERE, load

sys.path[:0] = [str(HERE.parent / "flow")]
from lib import net2sv  # noqa: E402

RESET = HERE / "reset"
MODELS = [HERE.parent / "flow" / "models" / "passive.sv", HERE.parents[1] / "computer" / "sim" / "parts" / "reset_apx803s.sv"]


def simulate(net, swap=(), without=()):
    """返回 (通过没有, 打印的字)。"""
    out = HERE / "build" / "small"
    out.mkdir(parents=True, exist_ok=True)
    (out / "reset.sv").write_text(net2sv.generate(net, "reset", MODELS, {"APX803S-29SA": "reset_apx803s"}, swap, without), encoding="utf-8")
    files = [out / "reset.sv", *MODELS, RESET / "tb_reset.sv"]
    text = ""
    for cmd in (["iverilog", "-g2012", "-s", "tb_reset", "-o", str(out / "reset.vvp"), *map(str, files)], ["vvp", "-n", str(out / "reset.vvp")]):
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text += p.stdout.decode("utf-8", "replace")
        if p.returncode:
            return False, text
    return "PASS" in text and "FAIL" not in text, text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--swap", nargs=2, default=())
    ap.add_argument("--without", nargs="+", default=())
    ap.add_argument("--net", type=Path)
    a = ap.parse_args()
    net = a.net or next(f for f in (RESET / "build" / "reset.net", RESET / "out" / "reset.net") if f.exists())
    b = load(net)
    if lost := [r for r in ("J1", "U1", "SW1", "D1") if r not in b.parts]:                    # 少了电阻不管，仿真会看出来
        sys.exit(f"{net} 里没有 {'、'.join(lost)}。位号要和书上的图一样：J1 插针，U1 复位芯片，SW1 按键，D1 红灯")
    if b.parts["U1"].value != "APX803S-29SA":
        sys.exit(f"U1 的值是 {b.parts['U1'].value}，应当写 APX803S-29SA：仿真的模型是按值找的")
    print(f"网表：{net.relative_to(HERE) if net.is_relative_to(HERE) else net}")
    good, text = simulate(net, [a.swap] if a.swap else (), a.without)
    print(text, end="")
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    main()
