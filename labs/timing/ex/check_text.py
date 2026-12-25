"""检查两道填数的练习：slack4 和 readpath。

    python3 ex/check_text.py slack4 ex/slack4.txt

答案当场从题目里的数算出来。填错时，如果正好等于某种常见的算错法，就告诉你可能错在哪。
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def slack4() -> dict[str, tuple]:
    """返回 {题目: (答案, 小数位数, [(常见的错误答案, 提示)][, 允许的误差])}。"""
    t = (HERE / "slack4.txt").read_text(encoding="utf-8")
    head = re.search(r"t_cq = ([\d.]+)\s+t_su = ([\d.]+)\s+t_hold = ([\d.]+)\s+目标周期 T = ([\d.]+)", t)
    cq, su, hd, T = (float(x) for x in head.groups())
    rows = {n: (float(a), float(b), float(c)) for n, a, b, c in re.findall(r"^#\s+([甲乙丙丁])\s+([\d.]+)\s+([\d.]+)\s+([+-]?[\d.]+)\s*$", t, re.M)}
    q: dict[str, tuple] = {}
    for n, (hi, lo, sk) in rows.items():
        q[f"{n} setup 余量"] = (T + sk - cq - hi - su, 1, [
            (T - sk - cq - hi - su, "skew 的方向反了：终点的时钟晚到，数据就多出这么多时间"),
            (T + sk - cq - hi, "漏了 t_su"), (T + sk - hi - su, "漏了 t_cq"), (T + sk - hi, "漏了 t_cq 和 t_su"),
            (T - cq - hi - su, "没有算 skew"), (T + sk - cq - lo - su, "用成了最快的逻辑：建立时间怕的是慢"),
            (-(T + sk - cq - hi - su), "正负号反了：来得及是正数")])
    for n, (hi, lo, sk) in rows.items():
        q[f"{n} hold 余量"] = (cq + lo - sk - hd, 1, [
            (cq + lo + sk - hd, "skew 的方向反了：终点的时钟晚到，旧值就要多保持这么久"),
            (lo - sk - hd, "漏了 t_cq：数据至少要等触发器的输出变"), (cq + lo - sk, "漏了 t_hold"), (cq + lo - hd, "没有算 skew"),
            (cq + hi - sk - hd, "用成了最慢的逻辑：保持时间怕的是快"), (-(cq + lo - sk - hd), "正负号反了：够用是正数")])
    need = {n: cq + hi + su - sk for n, (hi, lo, sk) in rows.items()}
    tmin = max(need.values())
    no_skew = max(cq + hi + su for hi, lo, sk in rows.values())
    q["最短周期"] = (tmin, 1, [(no_skew, "没有算 skew"), (min(need.values()), "要照顾最慢的那条路，不是最快的")])
    q["最高频率"] = (1000 / tmin, 0, [(1000 / no_skew, "没有算 skew"), (1000 / T, "这是目标周期的频率，不是最高频率")])
    q["降频救不了"] = (next(n for n, (hi, lo, sk) in rows.items() if cq + lo - sk - hd < 0), None, [
        ("丁", "丁差的是 setup，把周期放长就够了。想一想：哪个式子里没有 T？")])
    return q


def readpath() -> dict[str, tuple]:
    t = (HERE / "stopwatch_report.txt").read_text(encoding="utf-8")
    steps = re.findall(r"^\s*(clk-to-q|logic|routing|setup)\s+([\d.]+)\s+([\d.]+)\s+(?:Source|Net)\s+(\S+)", t, re.M)
    total = float(steps[-1][2])
    wire = sum(float(d) for k, d, *_ in steps if k == "routing")
    nets = [(float(d), n) for k, d, _, n in steps if k == "routing"]
    first = re.match(r"\w+", nets[0][1]).group(0)
    ends = re.match(r"([a-z]+)_", steps[-1][3]).group(1)
    # 报告里每一行都四舍五入过，自己加出来的和工具最后一行可能差 0.01，两个都算对
    return {
        "全长": (total, 2, [(total - 0.10, "最后一行 setup 也要算进去"), (total - 0.54, "第一行 clk-to-q 也要算进去")]),
        "连线": (wire, 2, [(total - wire, "这是连线以外的部分")], 0.016),
        "连线占百分之几": (100 * wire / total, 0, [(100 * (total - wire) / total, "这是连线以外的部分")], 1),
        "最高频率": (1000 / total, 0, []),
        "100 MHz 时的余量": (10 - total, 2, [(total - 10, "正负号反了：来得及是正数")]),
        "想到 200 MHz 还要砍掉": (total - 5, 2, [(5 - total, "问的是要砍掉多少，填正数")]),
        "最慢的一根线": (max(d for d, _ in nets), 2, []),
        "起点": (first, None, []),
        "终点": (ends, None, [(first, "这是起点")]),
    }


def main() -> int:
    name, path = sys.argv[1], Path(sys.argv[2])
    want = {"slack4": slack4, "readpath": readpath}[name]()
    given = {}
    for ln in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*([^#=]+?)\s*=\s*([^#]*?)\s*(?:#.*)?$", ln)
        if m:
            given[m.group(1)] = m.group(2)
    bad = 0
    for q, (ans, digits, wrong, *slop) in want.items():
        got = given.get(q, "?").replace("−", "-").replace("＋", "+").strip()
        say = ""
        if got in ("?", "？", ""):
            say = "还没有填"
        elif digits is None:
            if got != ans:
                say = f"填的是 {got}。" + next((h for w, h in wrong if got == w), "不对")
        else:
            try:
                v = float(re.sub(r"\s*(ns|MHz|%)$", "", got))
            except ValueError:
                say = f"填的是“{got}”，这不是一个数"
            else:
                tol = slop[0] if slop else 0.51 * 10 ** -digits        # 差在最后一位的四舍五入上，都算对
                if abs(v - ans) > tol:
                    say = f"填的是 {got}。" + next((h for w, h in wrong if abs(v - w) <= tol), "不对，再算一遍")
        if say:
            bad += 1
            print(f"  {q}：{say}")
    if bad:
        print(f"FAIL  {name}：{len(want)} 个空里有 {bad} 个要改")
        return 1
    print(f"PASS  {name}：{len(want)} 个空都对")
    return 0


if __name__ == "__main__":
    sys.exit(main())
