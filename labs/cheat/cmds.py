#!/usr/bin/env python3
"""附录《工具命令与支持矩阵》里的每一条命令，都在这里真的运行一遍。

命令写在 cmds/ 里，每件工具一个文件，格式是：
    $ 命令                     原样运行，工作目录是 labs/cheat；一个文件里的命令按次序跑，后面的可以用前面的产物
    | 说明                     网页上写在命令旁边的话，可以有几行；say_*.txt 里第一行是“意思”，第二行是“怎么办”，没有说明的只是准备工作
    = 正则                     输出里必须有它，可以有几行
    > 正则                     网页上显示输出里匹配的行（不写就不显示输出）
    ! 数字                     应有的退出码，不写就是 0

    python3 -B cmds.py                    全部跑一遍
    python3 -B cmds.py yosys sby          只跑这几个文件
    python3 -B cmds.py yosys --json       打印成 JSON，网页用它排版
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import time

from sim import B, ENV, HERE, sh

W = B / "cmds"


def load(name: str) -> list[dict]:
    out: list[dict] = []
    for i, t in enumerate((HERE / "cmds" / f"{name}.txt").read_text(encoding="utf-8").split("\n"), 1):
        if not t.strip() or t.startswith("#"):
            continue
        kind, rest = t[0], t[2:]
        if kind == "$":
            out.append({"cmd": rest, "text": [], "must": [], "keep": [], "rc": 0})
        elif not out or kind not in "|=>!":
            sys.exit(f"cmds/{name}.txt 第 {i} 行看不懂：{t}")
        elif kind == "!":
            out[-1]["rc"] = int(rest)
        else:
            out[-1][{"|": "text", "=": "must", ">": "keep"}[kind]].append(rest)
    return out


def run(name: str) -> list[dict]:
    W.mkdir(parents=True, exist_ok=True)
    rows = load(name)
    for r in rows:
        t0 = time.time()
        rc, out = sh(["bash", "-c", r["cmd"]], timeout=900)
        out = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out).replace(str(HERE) + "/", "").replace(str(HERE.parents[1]) + "/", "")
        out = re.sub(r"\S*/bin/ld: ", "ld: ", out)                       # 链接器的名字带着一长串安装路径，去掉
        r["secs"] = round(time.time() - t0, 1)
        miss = [m for m in r["must"] if not re.search(m, out, re.M)]
        r["ok"] = rc == r["rc"] and not miss
        r["why"] = "" if r["ok"] else f"退出码 {rc}（应为 {r['rc']}）；没有找到 {miss}\n" + "\n".join(out.split("\n")[-14:])
        r["out"] = [t.rstrip() for t in out.split("\n") if any(re.search(k, t) for k in r["keep"])]
    return rows


def missing(name: str) -> str:
    """这个文件里的命令缺什么；什么都不缺就返回空串。"""
    for r in load(name):
        for part in r["cmd"].split("&&"):
            word = next((w for w in part.split() if "=" not in w), "")
            for need in (word, "node") if word == "netlistsvg" else (word,):                  # netlistsvg 自己装在课程里，还要系统里有 node
                if need not in ("cd", "rm", "touch", "cp") and "/" not in need and not shutil.which(need, path=ENV["PATH"]):
                    return need
    if "sta" in name and not (HERE.parents[1] / ".tools/pdk/sky130_fd_sc_hd").is_dir():
        return "标准单元库（tools/setup.py --pdk）"
    if name == "layout" and not (HERE.parents[1] / "asic/gds/build/counter/run/final").is_dir():
        return "一次跑完的版图（make -C asic/gds gds D=counter）"
    return ""


def main(argv: list[str]) -> int:
    names = [a for a in argv if not a.startswith("-")] or sorted(p.stem for p in (HERE / "cmds").glob("*.txt"))
    bad, all_rows = 0, {}
    for n in names:
        if "--json" not in argv and missing(n):
            print(f"跳过  {n:<12} 没有装 {missing(n)}")
            continue
        rows = all_rows[n] = run(n)
        wrong = [r for r in rows if not r["ok"]]
        bad += len(wrong)
        if "--json" not in argv:
            print(f"{'PASS' if not wrong else 'FAIL'}  {n:<12} {len(rows)} 条命令，{sum(r['secs'] for r in rows):.0f} 秒")
            for r in wrong:
                print(f"  $ {r['cmd']}\n    " + r["why"].replace("\n", "\n    "))
            if "-v" in argv:
                for r in rows:
                    print(f"  $ {r['cmd']}   {r['secs']} s")
                    print("".join(f"      {t}\n" for t in r["out"]), end="")
    if "--json" in argv:
        print(json.dumps(all_rows, ensure_ascii=False))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
