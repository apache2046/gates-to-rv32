#!/usr/bin/env python3
"""“错误 × 防线”（make matrix 调用）。做法和缓存都是双发射那一份：cpu/dual/matrix.py 的 run()。

用法：python3 -B matrix.py [--only A,G] [--checks dense,fv] [--json] [--fresh] [--jobs 2]"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("dual_matrix", HERE.parent / "dual/matrix.py")
dual = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dual)

# (文件名, 编号, 改坏了什么)。S 开头的只是变慢，结果都对
BUGS = [
    ("rat__clear", "A", "提交时不看重命名表里记的是不是自己，一律改回“在寄存器堆里”"),
    ("core_ooo__intra", "B", "同一对里第二条的 `rs2` 要用第一条的结果，没有发现"),
    ("core_ooo__nobypass", "C", "派遣的那个周期，等的数正好上总线，没有去接"),
    ("core_ooo__flushrat", "D", "清空的时候忘了重命名表"),
    ("lsq__unknown", "E", "前面的存数正在算地址，取数就越了过去"),
    ("lsq__partial", "F", "存数只写了一个字节，取数要整个字，也从队列里拿"),
    ("lsq__oldest", "G", "前面有两条存数写同一个地方，拿了老的那条的值"),
    ("lsq__late", "H", "作废了的取数，回信来得晚，被后来的取数当成自己的"),
    ("core_ooo__exc1", "I", "两条一起提交时，没看第二条有没有异常"),
    ("core_ooo__irqany", "J", "中断随时可以插进来"),
    ("core_ooo__irqlate", "K", "`mret` 以后，要先提交一条指令才肯响应下一个中断"),
    ("rs__mdorder", "L", "乘除的 station 一次只看一条，看的却是最年轻的那条"),
    ("rs__youngest", "S1", "几条整数指令都齐了的时候，先送最年轻的"),
    ("lsq__nofwd", "S2", "不从队列里拿值，等存数写完再去读"),
]


def cap(cycles: int) -> str:
    """跑满这么多个周期还没有停，就算失败。正确的处理器跑最长的那个程序也用不了这么多。"""
    return f"VSFLAGS=--max\\ {cycles}"


CHECKS = {
    "cosim": ("示例程序", "cosim-all PLUS=+max=5000", False),
    "official": ("官方测试", f"vsim-rvtests {cap(5000)}", False),
    "platform": ("官方测试：异常和中断", f"platform {cap(400000)}", False),
    "random": ("随机程序", f"vsim-random N=60 {cap(20000)}", False),
    "dense": ("随机程序，相关性加密", f"dense N=60 {cap(20000)}", False),
    "irq": ("随机程序，插入中断", f"irq N=60 {cap(80000)}", False),
    "slow": ("随机程序，大量访存，存储器随机地慢", f"slow N=60 {cap(20000)}", False),
    "perf": ("周期数不许变多", "perf", False),
    "fv": ("形式验证", "fv-small", True),
}


def how(check: str, out: str) -> str:
    if check == "perf":
        m = dual.re.search(r"FAIL  (\d+) 个程序里有 (\d+) 个变慢了", out)
        return f"{m.group(2)} 个变慢了" if m else "停不下来" if "没有停机" in out else "结果不对" if "不一致" in out else "存储器的断言" if "编号" in out else "?"
    return dual_how("random" if check == "slow" else check, out)


def keys(here: Path, bugs: list, checks: dict) -> dict:
    """双发射那份钥匙不认识这里多出来的目标：它们在 Makefile 里的规则，和 make perf 要读的东西，算进各自的那一列。"""
    mk = (here / "Makefile").read_text(encoding="utf-8")
    rule = {n: "".join(dual.re.findall(rf"^{n}:.*\n(?:\t.*\n)+", mk, dual.re.M)) for n in ("slow", "perf", "fv-small")}
    names = [n.partition("+")[0] for n in dual.json.loads((here / "perf.json").read_text(encoding="utf-8"))]
    progs = [p for n in sorted(set(names)) for p in (here / f"prog/{n}.s", here.parent / f"prog/{n}.s") if p.exists()]
    own = {"slow": [rule["slow"]], "perf": [rule["perf"], here / "measure.py", here / "perf.json", *progs], "fv": [rule["fv-small"]]}
    return {k: dual.cachekey.sha(v, *own.get(k[1], [])) for k, v in dual_keys(here, bugs, checks).items()}


dual_how, dual.how = dual.how, how
dual_keys, dual.keys = dual.keys, keys
if __name__ == "__main__":
    sys.exit(dual.run(HERE, BUGS, CHECKS))
