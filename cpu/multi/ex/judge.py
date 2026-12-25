"""检查多周期处理器一章的练习（make ex-名字 调用，在 cpu/multi 里运行）。

  table 文件     微操作表：和处理器真实运行时每一步更新的东西对照（make path）
  count 文件     周期数：和仿真对照
  merge 文件     合并 EXEC 和 MEM：测试全部通过，取数和存数各省一个周期，存储器慢的时候也对
  area 顶层 上限 文件…    综合以后不超过多少个晶体管
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "path"))
sys.path.insert(0, str(HERE.parents[1] / "tb"))


def make(*args: str) -> tuple[int, str]:
    p = subprocess.run(["make", "-s", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode, p.stdout


def lines(name: str) -> list[tuple[int, list[str]]]:
    """练习文件里的有效行：（行号，各个词）。"""
    return [(n, t.split("#")[0].split()) for n, t in enumerate(Path(name).read_text(encoding="utf-8").split("\n"), 1) if t.split("#")[0].strip()]


def table(name: str) -> None:
    import path
    rc, out = make("path", "JSON=1")
    if rc:
        sys.exit(out)
    truth = {}
    for i in json.loads(out.strip().split("\n")[-1]):
        for c in i["cycles"]:
            truth.setdefault((i["asm"].split()[0], c["state"]), {k for k, _ in path.ops(c)})
    bad = 0
    for n, (insn, state, *ops) in lines(name):
        want = truth.get((insn, state))
        if want is None:
            sys.exit(f"FAIL  table：第 {n} 行，{insn} 不经过 {state}")
        if ops == ["?"]:
            print(f"还没填  第 {n} 行：{insn} 的 {state}")
        elif set(ops) - path.NAMES.keys() - {"-"}:
            print(f"看不懂  第 {n} 行：{' '.join(sorted(set(ops) - path.NAMES.keys()))}")
        elif set(ops) - {"-"} != want:
            got = set(ops) - {"-"}
            print(f"不对    第 {n} 行：{insn} 的 {state}，" + "，".join(([f"多写了 {len(got - want)} 样"] if got - want else []) + ([f"还少 {len(want - got)} 样"] if want - got else [])))
        else:
            continue
        bad += 1
    if bad:
        sys.exit(f"FAIL  table：还有 {bad} 行")
    if len({tuple(t[:2]) for _, t in lines(name)}) < 18:
        sys.exit("FAIL  table：少了几行，18 行都要留着")
    print("PASS  table：每一步都和处理器真实运行时的一样")


def count(name: str) -> None:
    bad = 0
    for n, (_, prog, _, lat, ans) in lines(name):
        if not ans.isdigit():
            print(f"还没填  第 {n} 行：{prog}，等待 {lat}")
            bad += 1
            continue
        rc, out = make(f"run-{prog}", f"PLUS=+lat={lat}")
        m = re.search(r"共 (\d+) 个周期", out)
        if rc or not m:
            sys.exit(out)
        d = int(ans) - int(m.group(1))
        if d:
            print(f"不对    第 {n} 行：{prog}，等待 {lat}，{'多' if d > 0 else '少'}算了 {abs(d)} 个周期")
            bad += 1
    if bad:
        sys.exit(f"FAIL  count：还有 {bad} 行")
    if len({(t[1], t[3]) for _, t in lines(name)}) < 4:
        sys.exit("FAIL  count：少了几行，四行都要留着")
    print("PASS  count：四个数都对")


def merge(name: str) -> None:
    dut = f"DUT={name}"
    base = int(re.search(r"(\d+) 个周期", make("vsim-rvtests")[1]).group(1))
    rc, out = make("vsim-rvtests", dut)
    m = re.search(r"(\d+) 个周期", out)
    if rc or not m:
        sys.exit(out.strip() + "\nFAIL  merge：存储器当个周期就应答时，已经不对了")
    now = int(m.group(1))
    print(f"41 个官方测试：原来 {base} 个周期，现在 {now} 个")
    if now > base - 814:
        sys.exit("FAIL  merge：这套测试里有 814 次取数和存数，每一次都该省下一个周期")
    for plus in ("+lat=1", "+lat=4", "+jitter=1", "+jitter=2"):
        rc, out = make("vsim-rvtests", dut, f"PLUS={plus}")
        if rc:
            sys.exit(out.strip() + f"\nFAIL  merge：存储器让它等的时候（{plus}）不对")
    rc, out = make("vsim-random", dut, "N=60", "PLUS=+jitter=3")
    if rc:
        sys.exit(out.strip() + "\nFAIL  merge：随机程序")
    print("PASS  merge：结果全对，每次取数和存数省下一个周期，存储器快慢都行")


def area(top: str, limit: str, *files: str) -> None:
    from area import measure
    got = sum(r["transistors"] for r in measure(top, " ".join(files)))
    if got > int(limit):
        sys.exit(f"FAIL  {top}：{got} 个晶体管，要求不超过 {limit} 个")
    print(f"PASS  {top}：{got} 个晶体管，不超过 {limit} 个")


if __name__ == "__main__":
    {"table": table, "count": count, "merge": merge, "area": area}[sys.argv[1]](*sys.argv[2:])
