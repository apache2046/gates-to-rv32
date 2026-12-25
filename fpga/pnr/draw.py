"""把一次布局画成平面图，再把最慢的那条路画在上面。

    python3 draw.py now 1            读 build/now_1.placed 和 results/now.json，写 results/now_1.svg

图也交进仓库：它来自一次几分钟的布局布线，写书的时候不必重来。
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "tools"), str(HERE.parent / "soc")]
import fpga_view as fv  # noqa: E402
import plan  # noqa: E402


def main() -> int:
    name, seed = sys.argv[1], sys.argv[2]
    steps = json.loads((HERE / f"results/{name}.json").read_text(encoding="utf-8"))["runs"][seed]["steps"]
    route: list[tuple[int, int]] = []
    for s in steps:
        for at in (tuple(s["from"]), tuple(s["loc"])):
            if not route or route[-1] != at:
                route.append(at)
    cs = fv.cells(HERE / f"build/{name}_{seed}.placed")
    out = HERE / f"results/{name}_{seed}.svg"
    out.write_text(fv.draw("ecp5-25", cs, plan.GROUPS, px=12, route=route), encoding="utf-8")
    print(f"{out.relative_to(HERE)}：{len(cs)} 个单元，路上经过 {len(route)} 个地方")
    return 0


if __name__ == "__main__":
    sys.exit(main())
