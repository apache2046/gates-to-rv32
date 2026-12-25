#!/usr/bin/env python3
"""部件里的算法和参考模型对照。有几个交互部件用 JavaScript 把硬件的行为另写了一遍；写错了，页面照样好看，所以要查。

    python3 -B test_models.py                  四个全部
    python3 -B test_models.py structlay        只查一个
    python3 -B test_models.py --seed 7         换一批随机数

  structlay    结构体怎样排：随机造 300 个 struct packed，每个字段的位宽、位置、读写，和 Icarus 比
  fifoknobs    随机测试的旋钮：随机拨 200 组，占用分布、覆盖、最后一行，和 labs/testbench 的真仿真比
  serialcalc   串口计算器：随机三万串字符（有些字节是坏的），回答和 labs/uartcalc/model.py 比
  zbbtry       Zbb 的 18 条指令：三千多组数，和 cpu/zbb/judge 的语义比；再故意改坏一条，必须比得出来

要有 Node.js；没有就跳过。“怎么按都不会坏”由 test_widgets.py 管。
"""
from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "labs/uartcalc"), str(ROOT / "cpu/zbb/judge")]
from env import tool_env  # noqa: E402

HEAD = """const fs = require('fs'); global.window = { LAB_WIDGETS: {} }; global.LAB = {};
eval(fs.readFileSync(process.argv[2], 'utf8'));
const W = window.LAB_WIDGETS, IN = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
"""


def sh(cmd: list, cwd: Path) -> str:
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", errors="replace")
    if p.returncode and cmd[0] != "vvp":
        sys.exit(out[-3000:])
    return out


def node(tmp: Path, widget: str, body: str, data, source: str = "") -> str:
    """在 node 里载入一个部件，跑一段代码。source：顶替部件的源代码。"""
    (tmp / "w.js").write_text(source or (ROOT / f"src/widgets/{widget}.js").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp / "t.js").write_text(HEAD + body, encoding="utf-8")
    (tmp / "in.json").write_text(json.dumps(data), encoding="utf-8")
    return sh(["node", "t.js", "w.js", "in.json"], tmp)


# ───────────────────────── structlay ─────────────────────────
def field(rnd: random.Random, k: int, room: int) -> tuple[str, list[str], int]:
    """一个字段：文字、名字、位宽。写法要多样：没有范围、一个范围、两个范围、倒着写的范围、一行两个名字、byte、enum。"""
    kind, n = rnd.choice(["one", "vec", "vec", "vec", "rev", "two", "pair", "byte", "bit", "op"]), f"f{k}"
    if kind == "one" or room < 4:
        return f"logic {n};", [n], 1
    if kind == "bit":
        return f"bit [2:0] {n};  // 三位", [n], 3
    if kind == "op":
        return f"op_t {n};", [n], 2
    if kind == "byte" and room >= 8:
        return f"byte unsigned {n};", [n], 8
    if kind == "two" and room >= 8:
        a, b = rnd.randint(1, 3), rnd.randint(1, 2)
        return f"logic [{a}:0][{b}:0] {n};", [n], (a + 1) * (b + 1)
    if kind == "pair" and room >= 6:
        w = rnd.randint(1, room // 2 - 1)
        return f"logic [{w - 1}:0] {n}, {n}b;", [n, n + "b"], w
    w = rnd.randint(1, min(room, 17))
    if kind == "rev":
        return f"logic [0:{w - 1}] {n};", [n], w
    lo = rnd.randint(0, 5)
    return f"logic [{lo + w - 1}:{lo}] {n};", [n], w


def structlay(rnd: random.Random, tmp: Path) -> str:
    cases = []
    while len(cases) < 300:
        room, lines, names = rnd.randint(1, 64), [], []
        for k in range(9):
            text, ns, w = field(rnd, k, room) if room else ("", [], 99)
            if w * len(ns) > room or not ns:
                break
            lines.append(text)
            names += [(n, w) for n in ns]
            room -= w * len(ns)
        if names:
            total, (who, ww) = sum(w for _, w in names), rnd.choice(names)
            text = "typedef struct packed {\n    " + "\n    ".join(lines) + "\n} t;" if rnd.random() < .5 else "\n".join(lines)
            cases.append({"text": text, "lines": lines, "names": names, "v": f"{rnd.getrandbits(total):x}", "who": who, "x": f"{rnd.getrandbits(ww):x}", "total": total})
    ours = node(tmp, "structlay", """
const M = W.structlay.model, out = [];
for (const c of IN) {
  const r = M.parse(c.text); if (r.error) { out.push('ERR ' + r.error); continue; }
  const v = BigInt('0x' + c.v), f = r.fields.find(f => f.name === c.who);
  out.push([r.total, ...r.fields.map(f => f.name + '=' + f.width + ':' + M.get(v, f).toString(16)), 'put=' + M.put(v, f, BigInt('0x' + c.x)).toString(16), 'lo=' + r.fields.map(f => f.lo).join(',')].join(' '));
}
console.log(out.join('\\n'));""", cases).strip().split("\n")
    sv = ["module tb; typedef enum logic [1:0] {A, B, C, E} op_t; logic [63:0] ones;", "int " + ", ".join(f"p{k}" for k in range(20)) + ";"]
    sv += [f"typedef struct packed {{ {' '.join(x.split('//')[0] for x in c['lines'])} }} t{i}; t{i} s{i};" for i, c in enumerate(cases)] + ["initial begin"]
    for i, c in enumerate(cases):
        enums, width = {x.split()[1].rstrip(";") for x in c["lines"] if x.startswith("op_t")}, dict(c["names"])

        def lit(n: str, x: str) -> str:
            return f"op_t'({width[n]}'h{x})" if n in enums else f"{width[n]}'h{x}"
        sv.append(f"s{i} = {c['total']}'h{c['v']}; $write(\"%0d\", $bits(s{i}));")
        sv += [f"$write(\" {n}=%0d:%0h\", $bits(s{i}.{n}), s{i}.{n});" for n, _ in c["names"]]
        for k, (n, w) in enumerate(c["names"]):                 # 位置：一个字段全写 1，看整个值里最低的 1 在哪里
            sv.append(f"s{i} = '0; s{i}.{n} = {lit(n, format((1 << w) - 1, 'x'))}; ones = 64'(s{i}); p{k} = 0; while (!ones[p{k}]) p{k}++;")
        sv.append(f"s{i} = {c['total']}'h{c['v']}; s{i}.{c['who']} = {lit(c['who'], c['x'])};")
        sv.append(f"$display(\" put=%0h lo={','.join(['%0d'] * len(c['names']))}\", s{i}, {', '.join(f'p{k}' for k in range(len(c['names'])))});")
    (tmp / "t.sv").write_text("\n".join([*sv, "end", "endmodule"]) + "\n", encoding="utf-8")
    sh(["iverilog", "-g2012", "-s", "tb", "-o", "t.vvp", "t.sv"], tmp)
    real = sh(["vvp", "-n", "t.vvp"], tmp).strip().split("\n")
    for a, b, c in zip(ours, real, cases):
        if a != b:
            sys.exit(f"FAIL  structlay：{c['text']}\n  部件    {a}\n  Icarus  {b}")
    if len(ours) != len(real):
        sys.exit(f"FAIL  structlay：部件答了 {len(ours)} 个，Icarus 答了 {len(real)} 个")
    return f"{len(cases)} 个结构体、{sum(len(c['names']) for c in cases)} 个字段，和 Icarus 一致"


# ───────────────────────── fifoknobs ─────────────────────────
def fifoknobs(rnd: random.Random, tmp: Path) -> str:
    lab, duts = ROOT / "labs/testbench", ("good", "lap", "full32", "push", "elseif")
    sets = [{"push": rnd.randrange(0, 101, 5), "pop": rnd.randrange(0, 101, 5), "seed": rnd.randint(1, 8), "n": rnd.choice([200, 2000, 2000, 5000]),
             "mix": rnd.random() < 0.5, "flags": rnd.random() < 0.5, "reset": rnd.random() < 0.4, "dut": rnd.choice(["good", *duts])} for _ in range(200)]
    ours = json.loads(node(tmp, "fifoknobs", "const M = W.fifoknobs.model; console.log(JSON.stringify(IN.map(o => M.run(o))));", sets))
    for d in duts:
        sh(["iverilog", "-g2012", "-s", "tb_random", "-o", tmp / f"{d}.vvp", "fifo.sv" if d == "good" else f"bugs/fifo_{d}.sv", "fifo_cov.sv", "tb_random.sv"], lab)

    def sim(o: dict) -> dict:
        plus = [f"+push={o['push']}", f"+pop={o['pop']}", f"+seed={o['seed']}", f"+n={o['n']}", "+cov", "+hist"] + [f"+{k}" for k in ("mix", "flags", "reset") if o[k]]
        out = sh(["vvp", "-n", tmp / f"{o['dut']}.vvp", *plus], lab)
        rows = re.findall(r"^ +(\d+) +(\d+|-)  \S", out, re.M)
        return {"hist": [int(n) for n in re.findall(r"^L \d+ (\d+)$", out, re.M)], "hits": [int(a) for a, _ in rows], "first": [0 if b == "-" else int(b) for _, b in rows],
                "line": re.search(r"^(PASS|FAIL)  .*$", out, re.M)[0]}
    with ThreadPoolExecutor(4) as pool:
        real = list(pool.map(sim, sets))
    for o, a, b in zip(sets, ours, real):
        diff = [k for k in b if a[k] != b[k]]
        if diff:
            sys.exit(f"FAIL  fifoknobs：{o} 的 {diff} 对不上\n  部件  {a['line']}\n  仿真  {b['line']}")
    return f"200 组旋钮，和仿真一致（其中 {sum(r['line'].startswith('FAIL') for r in real)} 组是写错的 FIFO 被抓住）"


# ───────────────────────── serialcalc ─────────────────────────
def serialcalc(rnd: random.Random, tmp: Path) -> str:
    import accept
    from model import answer
    cases = []
    for _ in range(30000):
        kind = rnd.random()
        q = accept.mixed(rnd) if kind < .5 else accept.spaced(rnd, accept.mixed(rnd)) if kind < .7 else "".join(rnd.choice("0123456789+-*/ x\r\n") for _ in range(rnd.randint(0, 9)))
        q = q.replace("=", "")
        hit = rnd.randrange(len(q)) if q and rnd.random() < .1 else -1                   # 第 hit 个字节坏了
        want = answer(q[:hit] + q[hit + 1:] if hit >= 0 else q, broken=hit >= 0) or ""
        cases.append(([[ord(c) & 255, k == hit] for k, c in enumerate(q)] + [[61, False]], want))
    got = json.loads(node(tmp, "serialcalc", """
const M = W.serialcalc.model, s = M.fresh(), out = [];
for (const c of IN) { let a = ''; for (const [b, bad] of c) a += M.push(s, b, bad); out.push(a); }
console.log(JSON.stringify(out));""", [c for c, _ in cases]))
    for (c, want), g in zip(cases, got):
        if want != g:
            sys.exit(f"FAIL  serialcalc：{''.join('▯' if x else chr(b) for b, x in c)!r} 应当回答 {want!r}，部件回答 {g!r}")
    return f"{len(cases)} 串字符，回答都和 model.py 一样"


# ───────────────────────── zbbtry ─────────────────────────
def zbbtry(rnd: random.Random, tmp: Path) -> str:
    import judge
    pairs = [(a, b) for a in judge.CORNERS for b in judge.CORNERS] + [(rnd.getrandbits(32) >> rnd.randrange(32), rnd.getrandbits(32) >> rnd.randrange(32)) for _ in range(3000)]

    def wrong(source: str) -> dict:
        got = json.loads(node(tmp, "zbbtry", "const o = {}; W.zbbtry.ops.forEach(x => { o[x[0]] = IN.map(p => x[2](p[0], p[1]) >>> 0); }); console.log(JSON.stringify(o));", pairs, source))
        if set(got) != set(judge.REF):
            sys.exit(f"FAIL  zbbtry：指令对不上：{sorted(set(got) ^ set(judge.REF))}")
        n = {k: sum(g != judge.REF[k][5](a, b & 31 if judge.REF[k][0] == "SH" else b) & judge.M for g, (a, b) in zip(got[k], pairs)) for k in got}
        return {k: v for k, v in n.items() if v}
    src = (ROOT / "src/widgets/zbbtry.js").read_text(encoding="utf-8")
    if wrong(src):
        sys.exit(f"FAIL  zbbtry：算错的次数 {wrong(src)}")
    broken = src.replace("(a | 0) < (b | 0) ? a : b", "a < b ? a : b")                 # min 改成无符号比较
    if broken == src or set(wrong(broken)) != {"min"}:
        sys.exit("FAIL  zbbtry：故意改坏的 min 没有被发现，这个测试自己坏了")
    return f"18 条指令 × {len(pairs)} 组数都对；故意改坏的 min 抓得住"


ALL = {"structlay": structlay, "fifoknobs": fifoknobs, "serialcalc": serialcalc, "zbbtry": zbbtry}


def main(argv: list[str]) -> int:
    seed = 1
    if "--seed" in argv:
        k = argv.index("--seed")
        seed = int(argv[k + 1])
        del argv[k:k + 2]
    if [a for a in argv if a not in ALL]:
        sys.exit(__doc__)
    if not shutil.which("node", path=tool_env()["PATH"]):
        print("PASS  没有 Node.js，跳过部件算法的对照")
        return 0
    for name in argv or ALL:
        with tempfile.TemporaryDirectory() as tmp:
            print(f"PASS  {name}：{ALL[name](random.Random(seed), Path(tmp))}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
