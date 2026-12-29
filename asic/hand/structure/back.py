"""打磨赢的，是结构，还是挑单元？把打磨过的网表写回 RTL，再交给工具。

    python3 back.py            每个故事最紧的两档时间，两方的赢家各写一份式子，综合六百次（十几分钟，结果录在 rec/）

一个单元写成一条 assign，接法一点不变，单元的名字不要了。工具拿到的结构和打磨过的网表一模一样，剩下的只有挑单元、调大小号。
它要是做得一样小，说明那一份的好处全在结构里，写成 RTL 谁都拿得到。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib"), str(HERE.parent / "llm")]
import cellnet as C  # noqa: E402
import compare as K  # noqa: E402
import decoder  # noqa: E402
import judge as J  # noqa: E402
import polish as Q  # noqa: E402
import read  # noqa: E402  （../llm/read.py：网表写成式子）
import toolside as T  # noqa: E402

WORK = C.ROOT / "asic/hand/build/structure/back"
STORIES = ("sbox", "crc8", "crc32", "mod3", "tick", "decoder")


def comb(m: dict, top: str) -> str:
    """read.rtl 给一根线只写一条 assign。同一根线接着几位输出时（立即数的符号位就是），其余几位在这里补上。"""
    text, last, more = read.rtl(m, top), {}, []
    drive = {c["connections"][q][0] for c in m["cells"].values() for q in C.OUTS[C.INFO[c["type"]]["short"]] if q in c["connections"]}
    for k, p in m["ports"].items():
        if p["direction"] == "output":
            for i, b in enumerate(p["bits"]):
                if b in drive:
                    last.setdefault(b, []).append(f"{k}[{i}]" if len(p["bits"]) > 1 else k)
    for same in last.values():
        more += [f"    assign {x} = {same[-1]};\n" for x in same[:-1]]
    return text.replace("endmodule\n", "".join(more) + "endmodule\n")


def equations(m: dict, top: str) -> str:
    """组合电路直接写；有触发器的，把触发器拿出来，其余写成式子，再接回去。"""
    ff = {f"r{i}": c for i, c in enumerate(c for c in m["cells"].values() if C.INFO[c["type"]]["kind"] == "ff")}
    if not ff:
        return comb(m, top)
    logic = {**m, "cells": {k: c for k, c in m["cells"].items() if C.INFO[c["type"]]["kind"] != "ff"},
             "ports": {**{k: p for k, p in m["ports"].items() if k != "clk"}, "st": {"direction": "input", "bits": [c["connections"]["Q"][0] for c in ff.values()]},
                       "nx": {"direction": "output", "bits": [c["connections"]["D"][0] for c in ff.values()]}}}
    inner = comb(logic, top + "_logic")
    ports = [f"    {p['direction']} logic {k}" for k, p in m["ports"].items()]                       # 计数器的端口都只有一位
    return inner + f"module {top} (\n" + ",\n".join(ports) + f"\n);\n    logic [{len(ff) - 1}:0] st, nx;\n    {top}_logic u (.*);\n    always_ff @(posedge clk) st <= nx;\nendmodule\n"


def winners(name: str) -> list[tuple[int, str, dict]]:
    """最紧的两档里，每一方打磨出来的赢家：[(时间, 文件名, 网表)]。"""
    if name == "decoder":
        sides, aims = {"dontcare": []}, decoder.AIMS
        for f in sorted((HERE / "nets/decoder").glob("dontcare_*.v")):
            m = C.read(f, "decoder")
            sides["dontcare"].append({"file": f.name, "net": m, "area": C.area(m), "delay": J.timing(m)})
    else:
        sides, aims = K.load(name), K.STORIES[name][5]
    out = []
    for rows in sides.values():
        out += [(t, r["file"], r["net"]) for t in aims for r in [K.at(rows, t)] if r][:2]
    return out


def check(name: str, m: dict, mine: dict) -> bool:
    if name == "decoder":
        return decoder.same_view(m)[0]
    if name == "crc32":                                     # 和它自己的来处比，长得像，才证得出来；来处在成绩单里已经证明过
        return Q.same({**m, "top": "crc32"}, {**mine, "top": "crc32"})[0]
    return K.STORIES[name][4]({**m, "top": K.STORIES[name][1]})[0]


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    print("面积 µm² @ 延迟 ps。式子→工具：打磨过的网表写成式子，工具综合六百次里最小的一份")
    print("            时间以内  打磨过的       式子→工具      多几成    从哪一份来")
    runs = 0
    for name in STORIES:
        top = "decoder" if name == "decoder" else K.STORIES[name][1]
        done = {}
        for t, file, m in winners(name):
            if file not in done:
                f = WORK / f"{name}_{Path(file).stem}.sv"
                text = equations(m, top)
                if not f.exists() or f.read_text(encoding="utf-8") != text:
                    f.write_text(text, encoding="utf-8")
                done[file] = T.sweep(f"back_{f.stem}", str(f.relative_to(C.ROOT)), top)
                runs += done[file][0]["runs"]
            r = K.at(done[file], t)
            if r and not check(name, r["net"], m):
                print(f"FAIL  {name} {file}：工具综合出来的和原来不一样")
                return 1
            a = C.area(m)
            print(f"  {name:<8}{t:>9}  {a:>5.0f} @{J.timing(m):<7.0f}" + (f"{r['area']:>5.0f} @{r['delay']:<7.0f}{100 * (r['area'] / a - 1):>+5.0f}%" if r else "    —" + " " * 14) + f"    {file[:-2]}", flush=True)
    print(f"PASS  {runs} 次综合，每一份赢家的功能都证明过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
