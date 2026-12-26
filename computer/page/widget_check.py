#!/usr/bin/env python3
"""页面上的小部件和真东西对不对得上。要有 Node.js；没有就跳过。

    python3 -B page/widget_check.py [多少条随机的字节流]

终端   随机的字节流同时送进 computer_term.js 和 sim/term_tb.cpp 里的参考模型，比较最后的画面、颜色、光标；
       再把录下来的 Linux 会话送进去，画出来的 640 × 480 个点和仿真的三张截图比，一个点也不许差。
总线   computer_bus.js 里“不切开”的算法，和 rec/bus.txt 里量出来的同一条命令的时间比。
"""
from __future__ import annotations

import base64
import json
import random
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMP, ROOT = HERE.parent, HERE.parents[1]
B = COMP / "build/widget"
sys.path.insert(0, str(ROOT / "tools"))
from env import which  # noqa: E402

node = shutil.which("node") or which("node") or next((str(p) for p in ROOT.glob(".tools/**/bin/node")), "")
if not node:
    print("跳过  小部件的核对：没有 Node.js")
    sys.exit(0)
B.mkdir(parents=True, exist_ok=True)

# ── 参考模型：从 term_tb.cpp 里原样取出 struct Model，配一个读标准输入的主程序 ──
text = (COMP / "sim/term_tb.cpp").read_text(encoding="utf-8")
model = text[text.index("struct Model {"):text.index("struct Bench {")]
(B / "ref.cpp").write_text("""#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
""" + model + """
int main() {
    for (std::string line; std::getline(std::cin, line);) {
        Model m;
        for (size_t i = 0; i + 1 < line.size(); i += 2) m.feed(uint8_t(std::stoi(line.substr(i, 2), nullptr, 16)));
        for (auto& r : m.screen) for (auto& c : r) std::printf("%02x%02x", c.color, c.ch);
        std::printf(" %d %d %d\\n", m.row, m.col, int(m.cursor));
    }
}
""", encoding="utf-8")
subprocess.run(["c++", "-std=c++17", "-O2", str(B / "ref.cpp"), "-o", str(B / "ref")], check=True)

rng = random.Random(5)
BITS = ["\x1b[{a}m", "\x1b[{a};{b}m", "\x1b[{r};{c}H", "\x1b[{r}H", "\x1b[H", "\x1b[J", "\x1b[2J", "\x1b[K", "\x1b[{n}A", "\x1b[{n}B", "\x1b[{n}C", "\x1b[{n}D", "\x1b[?25l", "\x1b[?25h",
        "\x1b(B", "\x1b[7m", "\x1b[0m", "\x1b[m", "\r", "\n", "\n", "\n", "\t", "\b", "\x1bc", "\x1b[999;999H", "\x1b[?1049h", "\x1b[1;31"]


def stream() -> bytes:
    out = b""
    for _ in range(rng.randrange(5, 260)):
        if rng.random() < 0.55:
            out += bytes(rng.choices(range(32, 127), k=rng.randrange(1, 40)))
        elif rng.random() < 0.05:
            out += rng.choice(["中", "é", "┌"]).encode()
        else:
            out += rng.choice(BITS).format(a=rng.choice([0, 1, 7, 22, 27, 39, 49, *range(30, 38), *range(40, 48), *range(90, 98), *range(100, 108), 5, 123]), b=rng.randrange(110),
                                           r=rng.randrange(0, 30), c=rng.randrange(0, 90), n=rng.randrange(0, 40)).encode()
    return out


many = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
streams = [stream() for _ in range(many)]
ref = subprocess.run([str(B / "ref")], input="\n".join(s.hex() for s in streams) + "\n", stdout=subprocess.PIPE, text=True, check=True).stdout.split("\n")

font = bytes(int(v, 16) for v in (COMP / "rtl/font.hex").read_text().split() if not v.startswith("//"))
log = (COMP / "rec/linux.txt").read_text(encoding="utf-8").split("\nPASS")[0]
cuts = [log.index("g1 login: ") + 10, log.index("\x1b[?1049l") - len("\x1b[1;1H\x1b[25;1H\x1b[K:q\x1b[1;1H\x1b[1;1H\x1b[25;1H\x1b[K- /etc/issue 1/1 100%\x1b[1;1H\x1b[25;1H\x1b[K") + 6, log.index("~ # poweroff") + 4]
job = {"streams": [s.hex() for s in streams], "font": base64.b64encode(font).decode(), "log": [log[:c].encode().hex() for c in cuts]}
(B / "job.json").write_text(json.dumps(job), encoding="utf-8")
(B / "run.js").write_text("""
const fs = require('fs');
global.window = {};
require(process.argv[2] + '/computer_term.js');
const { Term, dot } = window.LAB_WIDGETS.computer_term.model, job = JSON.parse(fs.readFileSync(process.argv[3])), out = { screens: [], shots: [] };
const feed = (t, hex) => { for (let i = 0; i < hex.length; i += 2) t.feed(parseInt(hex.substr(i, 2), 16)); return t; };
for (const s of job.streams) {
  const t = feed(new Term(), s); let r = '';
  for (let i = 0; i < 2000; i++) r += ('000' + t.mem[(t.top + i) % 2000].toString(16)).slice(-4);
  if ((t.top + t.row * 80 + t.col) % 2000 !== t.cur) r = '光标的地址和行列号对不上';
  out.screens.push(r + ' ' + t.row + ' ' + t.col + ' ' + (t.on ? 1 : 0));
}
const font = [...Buffer.from(job.font, 'base64')];
for (const s of job.log) for (const on of [true, false]) {
  const t = feed(new Term(), s), px = Buffer.alloc(640 * 400 * 3);
  t.on = on;
  for (let y = 0; y < 400; y++) for (let x = 0; x < 640; x++) px.set(dot(t, font, x, y), (y * 640 + x) * 3);
  out.shots.push(px.toString('base64'));
}
fs.writeFileSync(process.argv[4], JSON.stringify(out));
""", encoding="utf-8")
subprocess.run([node, str(B / "run.js"), str(ROOT / "src/widgets"), str(B / "job.json"), str(B / "out.json")], check=True)
got = json.loads((B / "out.json").read_text(encoding="utf-8"))
for k, (s, a, b) in enumerate(zip(streams, got["screens"], ref)):
    if a != b:
        n = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), -1)
        sys.exit(f"FAIL  第 {k + 1} 条随机的字节流：第 {n // 4} 格不一样（{a[n // 4 * 4:n // 4 * 4 + 4]} / {b[n // 4 * 4:n // 4 * 4 + 4]}），末尾 {a[8000:]} / {b[8000:]}")


def png(path: Path) -> list[bytes]:
    """仿真存的截图：8 位，每行一个过滤字节；返回 480 行，每行 640 × 3 个字节。"""
    d, at, idat, plte = path.read_bytes(), 8, b"", b""
    while at < len(d):
        n, kind = struct.unpack(">I4s", d[at:at + 8])
        body = d[at + 8:at + 8 + n]
        w, h, _, color = struct.unpack(">IIBB", body[:10]) if kind == b"IHDR" else (w, h, 0, color)  # noqa: F821
        plte, idat = body if kind == b"PLTE" else plte, idat + (body if kind == b"IDAT" else b"")
        at += 12 + n
    assert color == 3 and (w, h) == (640, 480)
    raw, rows = zlib.decompress(idat), []
    for y in range(h):
        assert raw[y * (w + 1)] == 0, "截图用了过滤"
        rows.append(b"".join(plte[3 * v:3 * v + 3] for v in raw[y * (w + 1) + 1:(y + 1) * (w + 1)]))
    return rows


for k in range(3):
    want = b"".join(png(COMP / f"rec/linux{k + 2}.png")[40:440])
    if want not in [base64.b64decode(got["shots"][2 * k + j]) for j in (0, 1)]:                  # 光标会闪：截图那一刻可能亮，也可能不亮
        bad = min(sum(want[i:i + 3] != g[i:i + 3] for i in range(0, len(want), 3)) for g in (base64.b64decode(got["shots"][2 * k + j]) for j in (0, 1)))
        sys.exit(f"FAIL  linux{k + 2}.png 和小部件画的有 {bad} 个点不一样")
print(f"PASS  computer_term：{many} 条随机的字节流（{sum(map(len, streams))} 个字节）和参考模型一样；录下来的 Linux 会话画出三张画面，和仿真的截图一个点也不差")

bus = COMP / "rec/bus.txt"
if bus.exists():
    (B / "bus.js").write_text("""
global.window = {};
require(process.argv[2] + '/computer_bus.js');
const { whole } = window.LAB_WIDGETS.computer_bus.model, r = [];
for (let n = 1; n <= 64; n++) r.push([whole('pr', n), whole('pw', n)]);
console.log(JSON.stringify(r));
""", encoding="utf-8")
    calc = json.loads(subprocess.run([node, str(B / "bus.js"), str(ROOT / "src/widgets")], stdout=subprocess.PIPE, text=True, check=True).stdout)
    seen = 0
    for t in bus.read_text(encoding="utf-8").splitlines():
        m = re.match(r"(pr|pw)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)$", t.strip())                # 哪种 · 几个字 · 几个周期 · 几条命令 · 最长低了几个周期
        if m and int(m[4]) == 1:                                                            # 只有一条命令的时候，切不切开都一样
            seen += 1
            if calc[int(m[2]) - 1][("pr", "pw").index(m[1])] != int(m[5]):
                sys.exit(f"FAIL  computer_bus：{t}，算出来的是 {calc[int(m[2]) - 1]}")
    if seen != 16:
        sys.exit(f"FAIL  computer_bus：应当有 16 种只有一条命令的访问，表里有 {seen} 种")
    print(f"PASS  computer_bus：{seen} 种只有一条命令的访问，算的片选时间和量的一样")
