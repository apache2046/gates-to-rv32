"""练习 nor2 的检查：把每个晶体管当成开关，四种输入各看一遍 Y 通到哪里。

N 管在栅极为 1 时接通，P 管在栅极为 0 时接通。Y 应当恰好通到 VPWR、VGND 里的一个：
两个都通是短路，两个都不通是悬空。
"""
import re
import sys
from pathlib import Path


def read(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(X\w+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(nfet|pfet)\b", line, re.I)
        if m:
            name, d, g, s, b, kind = m.groups()
            out.append({"name": name, "ends": (d, s), "gate": g, "bulk": b, "kind": kind.lower()})
    return out


def reach(fets: list[dict], level: dict[str, int], start: str) -> set[str]:
    seen, todo = {start}, [start]
    while todo:
        n = todo.pop()
        if n in ("VPWR", "VGND"):
            continue                                    # 电源和地是终点，不从它们穿过去
        for f in fets:
            if level.get(f["gate"]) == (1 if f["kind"] == "nfet" else 0) and n in f["ends"]:
                m = f["ends"][1] if f["ends"][0] == n else f["ends"][0]
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
    return seen


def main() -> int:
    fets = read(Path(sys.argv[1]))
    bad = []
    if len(fets) != 4:
        bad.append(f"应当有 4 个晶体管，读到 {len(fets)} 个")
    for f in fets:
        if f["bulk"] != ("VNB" if f["kind"] == "nfet" else "VPB"):
            bad.append(f"{f['name']} 是 {f['kind']}，体应当接 {'VNB' if f['kind'] == 'nfet' else 'VPB'}")
        if f["gate"] not in ("A", "B"):
            bad.append(f"{f['name']} 的栅极接在 {f['gate']} 上，应当接 A 或 B")
    print("A B   Y 通到")
    for a in (0, 1):
        for b in (0, 1):
            r = reach(fets, {"A": a, "B": b}, "Y")
            up, down = "VPWR" in r, "VGND" in r
            y = 1 if up and not down else 0 if down and not up else None
            text = "VPWR，输出 1" if y == 1 else "VGND，输出 0" if y == 0 else "VPWR 和 VGND：短路" if up else "哪儿也不通：悬空"
            want = 1 - (a | b)
            print(f"{a} {b}   {text}" + ("" if y == want else f"    应当输出 {want}"))
            if y != want:
                bad.append(f"A={a} B={b} 不对")
    print("PASS  nor2：四种输入都对" if not bad else "FAIL  nor2：" + "；".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
