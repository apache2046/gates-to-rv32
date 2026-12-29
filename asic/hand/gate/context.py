"""零件在处理器里是什么处境：信号什么时候到，后面还要用掉多少时间，要推多重的负载。

    python3 context.py                       带异常和中断的流水线 core_trap，把 ALU 挖出来，量它四周，写进 data/（几分钟）
    python3 context.py show                  打印上一次量的
    ctx = load("core_trap")                  {"arrive": {"a[0]": ps, …}, "slew": {…ns}, "late": {"y[0]": ps, …}, "load": {"y[0]": fF, …}}

做法：综合整颗处理器，但 ALU 只当成一个黑盒。剩下的网表里，ALU 的输入是一条条路的终点，ALU 的输出是另一批路的起点：
    arrive   从触发器走到 ALU 的这个输入，最晚什么时候到
    late     从 ALU 的这个输出再走到触发器，最慢的一条路还要多久（含建立时间）
于是整颗处理器的周期（只算穿过 ALU 的路）= max(arrive + ALU 自己 + late)。
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import netsta  # noqa: E402
import rival  # noqa: E402
from env import tool_env  # noqa: E402

ROOT, OUT = C.ROOT, HERE / "build" / "context"
CORES = {
    "core_trap": (["cpu/common/alu_pkg.sv", "cpu/common/rv_pkg.sv", "asic/hand/gate/rtl/alu_hole.sv", "cpu/common/regfile.sv", "cpu/common/decoder.sv", "cpu/common/lsu.sv", "cpu/trap/csr.sv",
                   "cpu/trap/core_trap.sv", "cpu/tb/synth_top.sv"], "-DCORE=core_trap -DTRAPS", "alu"),
}


def around(core: str, recipe: str = "speed", target: int = 1000) -> dict:
    """综合挖空了的处理器，返回网表：黑盒的脚变成顶层的端口 hole_脚名（方向反过来）。"""
    files, defs, black = CORES[core]
    P, lib = C.PDK, os.path.relpath(C.LIB["tt"], OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    seq = " ".join(f"-dont_use {P['prefix']}{x}" for x in ("lpflow*", "clk*", "edf*", "probe*"))
    ys = [f"read_liberty -lib -ignore_miss_func {lib}", f"read_verilog -sv {defs} " + " ".join(os.path.relpath(ROOT / f, OUT) for f in files), "hierarchy -check -top synth_top", "setattr -unset wiretype */w:ret",
          "synth -top synth_top -flatten -noabc -extra-map +/choices/kogge-stone.v", f"dfflibmap -liberty {lib} {seq}", "opt_merge", f"abc -liberty {lib} -constr TAG.constr -script TAG.abc {seq}", "opt_clean -purge",
          "setundef -zero", f"hilomap -singleton -hicell {P['tie'][0]} -locell {P['tie'][1]}", "opt_clean -purge", "write_json TAG.json"]
    abc, constr = rival.recipe_text(recipe, target), f"set_driving_cell {P['drive'][0]}\nset_load {P['load_ff']}\n"
    key = hashlib.sha256(("\n".join(ys) + abc + constr + "".join((ROOT / f).read_text(encoding="utf-8") for f in files)).encode()).hexdigest()[:12]
    tag = f"{core}_{recipe}_{target}_{key}"
    js = OUT / f"{tag}.json"
    if not js.exists():
        (OUT / f"{tag}.constr").write_text(constr, encoding="utf-8")
        (OUT / f"{tag}.abc").write_text(abc, encoding="utf-8")
        (OUT / f"{tag}.ys").write_text("\n".join(ys).replace("TAG", tag) + "\n", encoding="utf-8")
        r = subprocess.run(["yosys", "-q", "-l", f"{tag}.log", "-s", f"{tag}.ys"], cwd=OUT, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if r.returncode:
            raise SystemExit(r.stdout[-1500:])
    m = next(x for x in json.loads(js.read_text(encoding="utf-8"))["modules"].values() if int(str(x["attributes"].get("top", "0")), 2))
    inst, hole = next((i, c) for i, c in m["cells"].items() if c["type"] == black)
    del m["cells"][inst]
    for k, b in hole["connections"].items():
        m["ports"][f"hole_{k}"] = {"direction": {"input": "output", "output": "input"}[hole["port_directions"][k]], "bits": b}
    return m


class Late(netsta.Net):
    """一根晚出发的输入线：时序程序把输入端口的到达时间设成 0 的时候，换成我们要的时间。"""
    __slots__ = ("off", "_at")
    at = property(lambda self: self._at, lambda self, v: setattr(self, "_at", [getattr(self, "off", 0.0)] * 2 if v == [0.0, 0.0] else v))


def sta_from(m: dict, late: dict) -> netsta.Sta:
    """late：{线: ns}，这些输入线晚这么多才出发。"""
    class S(netsta.Sta):
        def _n(self, b):
            if b in late and b not in self.net:
                self.net[b] = Late()
                self.net[b].off = late[b]
            return super()._n(b)
    return S(m, C.library(), C.PDK)


def measure(core: str, recipe: str = "speed", target: int = 1000, input_ff: float = 5.0) -> dict:
    """input_ff：估计 ALU 每个输入脚有多重；这部分延迟算在前面的门头上。"""
    m = around(core, recipe, target)
    names = {f"{k[5:]}[{i}]": b for k, p in m["ports"].items() if k.startswith("hole_") and p["direction"] == "output" for i, b in enumerate(p["bits"])}
    outs = {f"{k[5:]}[{i}]": b for k, p in m["ports"].items() if k.startswith("hole_") and p["direction"] == "input" for i, b in enumerate(p["bits"])}
    base = sta_from(m, {b: -1e3 for b in outs.values()})                      # 黑盒的输出早早就到：剩下的是和 ALU 无关的路
    ctx = {"core": core, "recipe": recipe, "target": target, "arrive": {}, "slew": {}, "late": {}, "load": {}, "others": base.endpoints()[0]["need"]}
    for k, b in names.items():
        n = base.net.get(b) if isinstance(b, int) else None
        ctx["arrive"][k] = 1000 * max((x for x in n.at if x is not None), default=0.0) if n else 0.0
        ctx["slew"][k] = max(n.slew) if n else C.PDK["slew"]
    ends = {e["to"] for e in base.endpoints()}
    for k, b in outs.items():
        far = sta_from(m, {**{x: -1e3 for x in outs.values()}, b: 1e3}).endpoints()[0]
        ctx["late"][k] = far["need"] - 1e6 if far["need"] > 5e5 else -1e3
        ctx["load"][k] = 1000 * base.net[b].cap if b in base.net else 0.0
    ctx["endpoints"] = len(ends)
    return ctx


def load(core: str, recipe: str = "speed", target: int = 1000) -> dict:
    f = HERE / "data" / f"context_{core}_{recipe}.json"
    return json.loads(f.read_text(encoding="utf-8"))


def main() -> int:
    for core in CORES:
        for recipe in ("speed", "area"):
            f = HERE / "data" / f"context_{core}_{recipe}.json"
            if sys.argv[1:] != ["show"]:
                c = measure(core, recipe)
                f.parent.mkdir(exist_ok=True)
                f.write_text(json.dumps({k: ({a: round(x, 4) for a, x in v.items()} if isinstance(v, dict) else v) for k, v in c.items()}, indent=1) + "\n", encoding="utf-8")
            c = json.loads(f.read_text(encoding="utf-8"))
            row = lambda d, p: [v for k, v in d.items() if k.startswith(p + "[")]
            say = lambda x: f"{min(x):.0f} – {max(x):.0f}"
            print(f"{core}，配方 {recipe}：a 在 {say(row(c['arrive'], 'a'))} ps 到，b 在 {say(row(c['arrive'], 'b'))}，op 在 {say(row(c['arrive'], 'op'))}；"
                  f"结果后面还要 {say(row(c['late'], 'y'))} ps，负载 {say(row(c['load'], 'y'))} fF；和 ALU 无关的路最慢 {c['others']:.0f} ps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
