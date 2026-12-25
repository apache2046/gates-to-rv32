"""把 nextpnr 的时序报告（JSON）压成几行：最慢的一条路由哪几段组成。由 make path-NAME 调用。"""
import json
import sys


def pad(s: str, width: int) -> str:
    """补空格到固定宽度；一个汉字占两格。"""
    return s + " " * max(0, width - sum(2 if ord(c) > 0x2e80 else 1 for c in s))


def main() -> int:
    rep = json.load(open(sys.argv[1], encoding="utf-8"))
    fmax = max(v["achieved"] for v in rep["fmax"].values())
    # 只看从时钟沿出发、到时钟沿结束的路；从引脚进来、到引脚出去的不算
    path = next(p["path"] for p in rep["critical_paths"] if "<async>" not in p["from"] + p["to"])
    start = path[0]["from"]
    kind = "块 RAM " if "_RAM" in start["cell"] or start["port"].startswith(("RDATA", "DO")) else "触发器"
    part = {k: sum(s["delay"] for s in path if s["type"] == k) for k in ("clk-to-q", "logic", "routing", "setup")}
    n_logic = sum(s["type"] == "logic" for s in path)
    print(f"{sys.argv[2]}：最慢的一条路 {sum(part.values()):.2f} ns，最高 {fmax:.0f} MHz")
    for name, val in ((f"出发：{kind}从时钟沿到输出", part["clk-to-q"]), (f"逻辑：{n_logic} 段，多是进位链", part["logic"]),
                      ("连线", part["routing"]), ("到达：触发器的建立时间", part["setup"])):
        print(f"  {pad(name, 32)}{val:5.2f} ns")
    return 0


if __name__ == "__main__":
    sys.exit(main())
