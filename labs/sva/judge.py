"""四道练习的裁判：正确的设计不许误报，每一个犯规的都必须抓住。

    python3 -B judge.py rules3 ex build        检查 ex/rules3.sv（sol 就是检查参考答案）
"""
import re
import subprocess
import sys

# rules3、vacfix：一个测试台，+mode= 选哪一种犯规；报错的必须是指定的那条断言
MODES = {
    "rules3": [(0, None, "守规矩的部件"), (1, "a_pulse", "done 连着亮了两个周期"), (2, "a_nostart", "还在算就又来一个 start"), (3, "a_limit", "紧接着上一次启动，第 9 个周期才出结果")],
    "vacfix": [(0, None, "守规矩的接口"), (1, "a_hold", "等到一半放下了 valid"), (2, "a_data", "等到一半换了数据"), (3, "a_gap", "收下之后 valid 没有空出来"),
               (4, "a_limit", "等了 7 个周期")],
}
# arb_chk、uart_chk：六个设计同时跑，0 号正确，1 – 5 号各有一个错。每一个错只有一条规矩抓得住，少写一条就会放过一个
MANY = {"arb_chk": "ex/arb_dut.sv", "uart_chk": "ex/uart_dut.sv"}


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.stdout.decode("utf-8", "replace")


def failures(out: str) -> list[tuple[str, str, int]]:
    """（实例路径, 断言名, 时刻 ns）"""
    return [(m.group(2), m.group(3), int(m.group(1)) // 1000) for m in re.finditer(r"^\[(\d+)\] %Error: .*?Assertion failed in (\S+)\.(\w+): ", out, re.M)]


def main() -> int:
    name, where, build = sys.argv[1:4]
    mdir = f"{build}/x_{where}_{name}"
    log = run(["verilator", "-f", "verilator.f", "--top-module", f"tb_{name}", "-Mdir", mdir, *([MANY[name]] if name in MANY else []), f"{where}/{name}.sv",
               f"ex/tb_{name}.sv"])
    if "%Error" in log:
        print(re.search(r"%Error[\s\S]{0,900}", log).group(0))
        print(f"FAIL  {name}：没有通过编译")
        return 1
    sim, bad = [f"{mdir}/sim", "+verilator+quiet", "+verilator+error+limit+100000", f"+verilator+coverage+file+{build}/coverage.dat"], 0
    if name in MODES:
        for mode, want, what in MODES[name]:
            out = run([*sim, f"+mode={mode}"])
            got = failures(out)
            names = list(dict.fromkeys(a for _, a, _ in got))
            ok = "END" in out and (not got if want is None else want in names)
            say = f"{names[0]} 在 {got[0][2]} ns 报错" if got else "没有报错"
            hint = "" if ok else "，不应当报错" if want is None else f"，应当由 {want} 报错"
            bad += not ok
            print(f"  {'✓' if ok else '✗'} {what}：{say}{hint}")
    else:
        out = run(sim)
        by: dict[int, list] = {v: [] for v in range(6)}
        for path, a, t in failures(out):
            by[int(re.search(r"dut\D*(\d)", path).group(1))].append((a, t))
        for v, got in by.items():
            ok = "END" in out and bool(got) == (v > 0)
            say = f"{got[0][0]} 在 {got[0][1]} ns 最先报错" if got else "没有报错"
            bad += not ok
            print(f"  {'✓' if ok else '✗'} {v} 号{'（正确的）' if v == 0 else '（有错的）'}：{say}")
    print(f"FAIL  {name}：{bad} 项不对" if bad else f"PASS  {name}：不误报，也没有放过一个")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
