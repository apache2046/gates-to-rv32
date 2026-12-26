"""编译并运行 first.sv：上电的头几毫秒，FPGA 和 flash 谁先醒。

    python3 first.py                          G1 的接法
    python3 first.py --CHIP 0 --SLOPE 1.2     没有复位芯片，3.3 V 每毫秒升 1.2 V
    python3 first.py --table 1                把允许的斜率试一遍，两种复位电路各占一列
"""
import shutil
import subprocess

from show import HERE, answer, given, option, table

SLOPES = (0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.9, 3.0, 5.0, 10.0)


def build():
    for tool in ("iverilog", "vvp"):
        if not shutil.which(tool):
            raise SystemExit(f"没有找到 {tool}，装法见“装好工具”那一章")
    (HERE / "build").mkdir(exist_ok=True)
    subprocess.run(["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-s", "tb_first", "-o", "build/first.vvp", "first.sv"], cwd=HERE, check=True)


def run(slope, chip, trip=0.87, extra=0.0):
    """返回仿真打印的每一行。"""
    p = subprocess.run(["vvp", "-n", "build/first.vvp", f"+slope={slope}", f"+chip={int(chip)}", f"+trip={trip}", f"+extra={extra}"],
                       cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.stdout.decode("utf-8").splitlines()


def moment(lines, text):
    """第一次出现这句话是几毫秒。"""
    return next((float(t.split(" ms")[0]) for t in lines if text in t), None)


def main():
    build()
    if not given("table"):
        lines = run(option("SLOPE", 1.9), option("CHIP", 1), option("TRIP", 0.87), option("EXTRA", 0))
        print("\n".join(lines))
        raise SystemExit(0 if lines[-1].startswith("PASS") else 1)
    out = []
    for s in SLOPES:
        pull, chip = run(s, 0), run(s, 1)
        out.append([s, moment(pull, "要位流"), moment(pull, "醒了"), pull[-1].startswith("PASS"), moment(chip, "松手"), chip[-1].startswith("PASS")])
    if answer(out):
        return
    table(["3.3 V 每毫秒升", "只有上拉：几毫秒去读", "flash 几毫秒醒", "", "有复位芯片：几毫秒松手", ""],
          [[f"{s:g} V", f"{a:.2f}", f"{b:.2f}", "亮" if ok else "暗", f"{c:.0f}", "亮" if good else "暗"] for s, a, b, ok, c, good in out])


if __name__ == "__main__":
    main()
