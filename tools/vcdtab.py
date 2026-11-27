"""Print signals of a VCD as a text table, one row per sample time (authoring / debugging aid).

    python3 -B tools/vcdtab.py labs/c08_verify/build/fv_lap/engine_0/trace.vcd clk rst count wr_ptr rd_ptr
    python3 -B tools/vcdtab.py some.vcd --list                 # names of all signals
    python3 -B tools/vcdtab.py some.vcd a b --step 10 --t0 0 --t1 200 [--at-edge clk]

Times are in VCD ticks.  Without --step the table has one row per time at which any listed
signal changes.  --at-edge NAME samples just before each rising edge of NAME.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "book"))
from wave import Vcd  # noqa: E402


def fmt(v: str) -> str:
    if len(v) == 1:
        return v
    if set(v) <= {"0", "1"}:
        return format(int(v, 2), "x")
    return v if len(v) <= 8 else "x" if "x" in v else "z"


def main(argv: list[str]) -> int:
    path, names, opt = argv[0], [], {}
    it = iter(argv[1:])
    for a in it:
        if a == "--list":
            opt["list"] = True
        elif a.startswith("--"):
            opt[a[2:]] = next(it)
        else:
            names.append(a)
    vcd = Vcd(path)
    if opt.get("list"):
        for k, s in vcd.sigs.items():
            print(f"{s.width:4d}  {k}")
        return 0
    sigs = [vcd.get(n) for n in names]
    t0, t1 = int(opt.get("t0", 0)), int(opt.get("t1", vcd.end))
    if "at-edge" in opt:
        ck = vcd.get(opt["at-edge"])
        times = [t - 1 for t, v in zip(ck.times, ck.vals) if v == "1" and t0 <= t <= t1 and t > 0]
    elif "step" in opt:
        times = list(range(t0, t1 + 1, int(opt["step"])))
    else:
        times = sorted({t for s in sigs for t in s.times if t0 <= t <= t1})
    width = [max(len(n.split(".")[-1]), 4) for n in names]
    print("time".rjust(8), *[n.split(".")[-1].rjust(w) for n, w in zip(names, width)])
    for t in times:
        print(str(t).rjust(8), *[fmt(s.at(t)).rjust(w) for s, w in zip(sigs, width)])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
