"""《五级流水（上）》（pipe1）按实测数据画的图：时空图、每一段的深度、级间寄存器里装了多少位、一条指令的旅程。

时空图的画法 spacetime() 和取数据的 view() 下篇也用（gens/pipe2.py）。数据全部来自 make pipe-名字：真实仿真的逐周期记录。
"""
from __future__ import annotations

import json
import re
import sys

import markup
from figlib import Fig, tw
from genlib import gen, run

LAB = "cpu/pipe"
ROOT = markup.ROOT
sys.path.insert(0, str(ROOT / "tools"))
import pipeview  # noqa: E402
import rvsim  # noqa: E402

NAIVE = "FORWARD=0 STALL=0 FLUSH=0"
ROLE = {"IF": "io", "ID": "ctl", "EX": "comb", "MEM": "mem", "WB": "seq"}
STAGES = list(ROLE)


def drawn(pg, f: Fig, name: str, cap: str, ident: str, src: str) -> str:
    """画好的图 → 编号的图。文字出界、互相压住会进构建日志。"""
    for w in f.lint():
        pg.warns.append(f"图 {name}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=ident, src=src)


def view(prog: str, flags: str = "", save: list[str] | None = None) -> dict:
    """跑一次 make pipe-名字，拿到还原好的时空图数据。"""
    res = run(f"make -s pipe-{prog} VIEW=--json" + (f" {flags}" if flags else ""), LAB, save=save)
    d = json.loads(res.out[res.out.index("{"):].split("\n")[0])
    for r in d["rows"]:
        r["stages"] = {int(t): s for t, s in r["stages"].items()}
    d["files"] = res.files
    return d


# 反汇编出来的写法换成源程序里的伪指令，读起来短得多
def short(text: str) -> str:
    text = re.sub(r"^addi zero, zero, 0$", "nop", text)
    text = re.sub(r"^addi (\w+), zero, (-?\w+)$", r"li \1, \2", text)
    text = re.sub(r"^addi (\w+), (\w+), 0$", r"mv \1, \2", text)
    text = re.sub(r"^jalr zero, 0\(ra\)$", "ret", text)
    text = re.sub(r"^jal zero, (.+)$", r"j \1", text)
    text = re.sub(r"^bne (\w+), zero, ", r"bnez \1, ", text)
    return "（数据）" if text.startswith(".word") else text


def value(h: str) -> str:
    """八位十六进制 → 好读的数：小的写十进制，别的写十六进制，不确定的写 x。"""
    if re.search("[xXzZ]", h):
        return "x"
    n = int(h, 16)
    s = n - (1 << 32) if n >> 31 else n
    return str(s) if abs(s) < 10000 else f"0x{n:x}"


def spacetime(d: dict, t0: int = 1, t1: int = 0, reads: str = "", notes: dict[int, str] | None = None, width: int = 860, arrows: bool = True,
              ops: bool = True, pitch: int = 30) -> Fig:
    """时空图。reads=寄存器名：标出每次读它读到的是新值还是旧值。notes：{行的 pc: 右边写的话}。ops=False：不管操作数对不对。
    pitch：一行有多高，格子总是 24 高；要画 forwarding 的箭头就给大一点。"""
    t1 = min(t1 or d["cycles"], d["cycles"])
    rows = [r for r in d["rows"] if any(t0 <= t <= t1 for t in r["stages"]) or (r["killed"] is not None and t0 <= r["killed"] + 1 <= t1)]
    notes = dict(notes or {})
    reg = rvsim.REG_INDEX[reads] if reads else 0
    hot_cell, ok_cell = set(), set()
    for k, r in enumerate(rows):
        for o in r["ops"]:
            if reads and o["reg"] == reg and t0 <= o["t"] - 1 <= t1:
                (ok_cell if o["ok"] else hot_cell).add((k, o["t"] - 1))
                notes.setdefault(r["pc"], f"读到 {value(o['val'])}，" + ("新值" if o["ok"] else "旧值"))
        if reads and r["rd"] == reg and any(s == "WB" and t0 <= t <= t1 for t, s in r["stages"].items()):
            notes.setdefault(r["pc"], f"写 {reads} = {value(r['wb'])}")
        bad = [o for o in r["ops"] if ops and not o["ok"] and t0 <= o["t"] <= t1]
        if bad and not reads:
            notes.setdefault(r["pc"], f"{rvsim.ABI[bad[0]['reg']]} 用了 {value(bad[0]['val'])}，应当是 {value(bad[0]['want'])}")
        if r["shadow"] and "WB" in r["stages"].values():
            notes.setdefault(r["pc"], "不该执行")
    lab_w = 42 + max(max(tw(short(r["text"]), 12, True) for r in rows) * 1.02, 96)
    note_w = max([tw(s, 12) for r in rows if (s := notes.get(r["pc"]))] + [0]) + (16 if any(r["pc"] in notes for r in rows) else 0)
    n = t1 - t0 + 1
    cw = min(52.0, (width - 8 - lab_w - note_w) / n)
    rh, ch = pitch, 24
    total = lab_w + cw * n + note_w + 8
    f = Fig(round(total), 34 + rh * len(rows) + 4)
    f.text(lab_w - 10, 12, "时钟周期", 11.5, "f-dim", anchor="end")
    for t in range(t0, t1 + 1):
        x = lab_w + (t - t0 + .5) * cw
        f.text(x, 12, str(t), 12, "f-ink2", mono=True, weight=600)
        f.line(x - cw / 2, 24, x - cw / 2, 30 + rh * len(rows), role="io", width=.6)
    boxes = {}
    size = 11.5 if cw >= 42 else 11
    for k, r in enumerate(rows):
        y = 30 + k * rh
        bad_row = r["shadow"] and "EX" in r["stages"].values()
        f.text(4, y + 12, f"{r['pc']:02x}", 11, "f-dim", anchor="start", mono=True)
        f.text(36, y + 12, short(r["text"]), 12, "t-hot" if bad_row else "f-dim" if r["killed"] is not None else "f-ink", anchor="start",
               mono=short(r["text"]).isascii(), weight=600)
        prev = None
        for t in sorted(r["stages"]):
            s = r["stages"][t]
            if t0 <= t <= t1:
                x = lab_w + (t - t0) * cw
                again = prev == s                                     # 同一段又待了一个周期：在等
                role = "hot" if (k, t) in hot_cell or (ops and s == "EX" and any(not o["ok"] and o["t"] == t for o in r["ops"])) else ROLE[s]
                extra = 'stroke-width="1.4"' + (' stroke-dasharray="4 3"' if again else "") + (' opacity=".5"' if r["killed"] is not None else "")
                f.rect(x + 1.5, y, cw - 3, ch, f"f-{role}", 5, extra)
                f.text(x + cw / 2, y + ch / 2, s + ("…" if again and cw >= 44 else ""), size, f"t-{role}", mono=True, weight=700)
                if (k, t) in ok_cell:
                    f.rect(x + 1.5, y, cw - 3, ch, "b-none s-mem", 5, 'stroke-width="2.2"')
                boxes[k, t] = (x + 1.5, y, cw - 3, ch)
            prev = s
        if r["killed"] is not None and t0 <= r["killed"] + 1 <= t1:
            x, m = lab_w + (r["killed"] + 1 - t0 + .5) * cw, y + ch / 2
            f.raw(f'<path d="M{x - 6:g},{m - 6:g} L{x + 6:g},{m + 6:g} M{x + 6:g},{m - 6:g} L{x - 6:g},{m + 6:g}" class="b-none s-hot" stroke-width="2.2"/>')
        if r["pc"] in notes:
            hot = notes[r["pc"]] == "不该执行" or "应当" in notes[r["pc"]] or "旧值" in notes[r["pc"]]
            f.text(lab_w + cw * n + 10, y + 12, notes[r["pc"]], 12, "t-hot" if hot else "f-ink2", anchor="start", weight=600)
    if arrows:
        index = {id(r): k for k, r in enumerate(rows)}
        where = {n: index.get(id(r)) for n, r in enumerate(d["rows"])}
        done = set()
        for k, r in enumerate(rows):
            for o in r["ops"]:
                src, t = where.get(o["row"]), o["t"]
                if o["from"] == "RF" or src is None or (src, k, o["from"]) in done:
                    continue
                if o["from"] == "BYP":
                    t -= 1                                             # 先写后读发生在 ID 段
                if (src, t) not in boxes or (k, t) not in boxes:
                    continue
                done.add((src, k, o["from"]))
                (x, ya, w, h), (_, yb, _, _) = boxes[src, t], boxes[k, t]
                px = x + w - 7 if k - src > 1 else x + w / 2
                role = "seq" if o["from"] == "BYP" else "gold"
                f.raw(f'<path d="M{px:g},{ya + h:g} V{yb - 1:g}" style="stroke:var(--paper);stroke-width:5;fill:none"/>')
                f.wire((px, ya + h), "v", yb - .5, role=role, width=2.2)
    return f


@gen("pipe1_view")
def pipe1_view(pg, pos, kw, cap):
    """@gen pipe1_view prog=indep flags="FORWARD=0 …" t0=1 t1=13 reads=t0 id=名"""
    d = view(kw["prog"], kw.get("flags", ""))
    f = spacetime(d, int(kw.get("t0", 1)), int(kw.get("t1", 0)), kw.get("reads", ""), ops=kw.get("ops", "1") != "0")
    return drawn(pg, f, "pipe1_view", cap, kw.get("id", f"view_{kw['prog']}"), f"make pipe-{kw['prog']}")


# ─────────────────────────── 每一段有多深 ───────────────────────────
@gen("pipe1_depth")
def pipe1_depth(pg, pos, kw, cap):
    """单周期那条长路，和朴素流水线五段各自最长的路，按级数的比例画。"""
    one = json.loads(run("make -s stages-single STAGEFLAGS=--json", LAB).out)
    five = json.loads(run(f"make -s stages STAGEFLAGS=--json {NAIVE}", LAB).out)
    x0, k = 96, 700 / one["total"]
    f = Fig(860, 330)
    f.text(x0 - 10, 47, "单周期", 13, weight=650, anchor="end")
    x = x0
    for s, role in zip(one["steps"], ("io", "ctl", "comb", "mem", "seq")):
        w = s["levels"] * k
        f.box(x + 1, 30, w - 2, 34, "", role=role, rx=4)
        if w > 60:
            f.text(x + w / 2, 47, f"{s['stage']} {s['levels']}", 12, weight=650)
        else:
            f.text(x + w / 2, 18, f"{s['stage']} {s['levels']}", 11.5, "f-ink2", anchor="end" if s["levels"] < 3 else "middle")
        x += w
    f.text(x + 6, 47, f"共 {one['total']}", 13, weight=700, anchor="start")
    lim = x0 + five["total"] * k
    f.rect(lim, 92, x0 + 700 - lim + 1, 196, "f-paper", 0, 'stroke-width="0"')
    names = {"IF": "取指", "ID": "译码", "EX": "执行", "MEM": "访存", "WB": "写回"}
    for i, s in enumerate(five["steps"]):
        y, w = 100 + i * 38, s["levels"] * k
        f.text(x0 - 10, y + 15, f"{s['stage']} {names[s['stage']]}", 13, weight=650, anchor="end")
        f.box(x0 + 1, y, w - 2, 30, "", role=ROLE[s["stage"]], rx=4)
        f.text(x0 + w / 2, y + 15, str(s["levels"]), 12.5, weight=700)
        if s["levels"] < five["total"]:
            f.rect(x0 + w + 1, y, lim - x0 - w - 2, 30, "b-none s-io", 4, 'stroke-width="1" stroke-dasharray="4 4"')
            f.text((x0 + w + lim) / 2, y + 15, f"空等 {five['total'] - s['levels']}", 11.5, "f-dim")
    f.line(lim, 78, lim, 292, role="hot", width=2, dash=True)
    f.text(lim + 10, 104, f"时钟周期不能短于 {five['total']} 级", 12.5, "t-hot", weight=650, anchor="start")
    f.text(lim + 10, 124, "五段都用同一个时钟，谁最长听谁的", 12, "f-ink2", anchor="start")
    f.text(x0, 312, "长度和要穿过的门的级数成正比", 12, "f-dim", anchor="start")
    return drawn(pg, f, "pipe1_depth", cap, "pipe1_depth", "make stages、make stages-single")


# ─────────────────────────── 谁陪着指令走多远 ───────────────────────────
def struct_bits(text: str, name: str) -> dict[str, int]:
    """从 core_pipe.sv 里读出一个级间寄存器的各个字段有几位（ctrl、ret 除外）。"""
    body = re.search(r"typedef struct packed \{((?:(?!typedef).)*?)\} " + name + "_t;", text, re.S).group(1)
    return {m.group(2): int(m.group(1) or 0) + 1 for m in re.finditer(r"^\s*logic\s*(?:\[(\d+):0\])?\s*(\w+);", body, re.M)}


@gen("pipe1_carry")
def pipe1_carry(pg, pos, kw, cap):
    text = (ROOT / LAB / "core_pipe.sv").read_text(encoding="utf-8")
    kept = json.loads(run("make -s stages STAGEFLAGS=--json", LAB).out)["kept"]
    regs = ["if_id", "id_ex", "ex_mem", "mem_wb"]
    bits = {r: struct_bits(text, r) for r in regs}
    bits["id_ex"].pop("insn")                                          # 只为退休记录带着，综合时删掉了
    ctrl = [0] + [kept[r] - sum(bits[r].values()) for r in regs[1:]]     # 剩下的就是还有人用的控制信号
    if kept["if_id"] != sum(bits["if_id"].values()) or not ctrl[1] > ctrl[2] > ctrl[3] > 0:
        return pg.error(f"pipe1_carry：综合后剩下的位数 {kept} 和结构体对不上：{bits}")
    # 名字, 产生的段, [经过的寄存器: 位数], 用到它的段, 颜色
    rows = [("valid", 0, {0: 1, 1: 1, 2: 1, 3: 1}, [1, 2, 3, 4], "io"),
            ("insn", 0, {0: bits["if_id"]["insn"]}, [1], "data"),
            ("pc", 0, {0: bits["if_id"]["pc"], 1: bits["id_ex"]["pc"]}, [2], "data"),
            ("控制信号 ctrl", 1, {1: ctrl[1], 2: ctrl[2], 3: ctrl[3]}, [2, 3, 4], "ctl"),
            ("rd", 1, {k: bits[regs[k]]["rd"] for k in (1, 2, 3)}, [4], "ctl"),
            ("rs1、rs2 的编号", 1, {1: bits["id_ex"]["rs1"] + bits["id_ex"]["rs2"]}, [2], "ctl"),
            ("funct3", 1, {1: bits["id_ex"]["funct3"], 2: bits["ex_mem"]["funct3"]}, [2, 3], "ctl"),
            ("imm", 1, {1: bits["id_ex"]["imm"]}, [2], "data"),
            ("rs1_data", 1, {1: bits["id_ex"]["rs1_data"]}, [2], "data"),
            ("rs2_data，要存的数", 1, {1: bits["id_ex"]["rs2_data"], 2: bits["ex_mem"]["store_data"]}, [2, 3], "data"),
            ("result", 2, {2: bits["ex_mem"]["result"]}, [3], "data"),
            ("wb_data", 3, {3: bits["mem_wb"]["wb_data"]}, [4], "seq")]
    for k, r in enumerate(regs):
        if sum(row[2].get(k, 0) for row in rows) != kept[r]:
            return pg.error(f"pipe1_carry：{r} 各行加起来是 {sum(row[2].get(k, 0) for row in rows)}，综合后是 {kept[r]}")
    x0, cw, rh, y0 = 158, 78, 27, 46
    f = Fig(870, y0 + rh * len(rows) + 44)
    sx = lambda s: x0 + (2 * s + .5) * cw                              # noqa: E731 - 第 s 段的中线
    rx = lambda k: x0 + (2 * k + 1) * cw                               # noqa: E731 - 第 k 个寄存器的左边
    for s, name in enumerate(STAGES):
        f.text(sx(s), 18, name, 13.5, weight=700)
    for k, name in enumerate(("IF/ID", "ID/EX", "EX/MEM", "MEM/WB")):
        f.rect(rx(k) + 6, 32, cw - 12, rh * len(rows) + 48, "f-gold", 6, 'stroke-width="1.2" opacity=".55"')
        f.text(rx(k) + cw / 2, 18, name, 12.5, "t-gold", weight=700)
    for i, (name, born, at, used, role) in enumerate(rows):
        y = y0 + i * rh + rh / 2
        f.text(x0 - 6, y, name, 12, "f-ink", anchor="end", mono=name.isascii(), weight=600)
        f.line(sx(born), y, sx(max(used)), y, role=role, width=3)
        f.raw(f'<circle cx="{sx(born):g}" cy="{y:g}" r="5" class="b-paper s-{role}" stroke-width="2"/>')
        for s in used:
            f.dot(sx(s), y, role, r=5)
        for k, b in at.items():
            f.rect(rx(k) + 17, y - 10, cw - 34, 20, f"f-{role}", 5, 'stroke-width="1.3"')
            f.text(rx(k) + cw / 2, y, str(b), 12, mono=True, weight=700)
    y = y0 + rh * len(rows) + 18
    f.text(x0 - 6, y, "合计（位）", 12.5, "f-ink", anchor="end", weight=700)
    for k, r in enumerate(regs):
        f.text(rx(k) + cw / 2, y, str(kept[r]), 13.5, "t-gold", mono=True, weight=700)
    f.raw(f'<circle cx="{sx(4) - 30:g}" cy="{y - 9:g}" r="5" class="b-paper s-data" stroke-width="2"/>')
    f.text(sx(4) - 20, y - 9, "产生", 11.5, "f-ink2", anchor="start")
    f.dot(sx(4) - 30, y + 9, "data", r=5)
    f.text(sx(4) - 20, y + 9, "用到", 11.5, "f-ink2", anchor="start")
    return drawn(pg, f, "pipe1_carry", cap, "pipe1_carry", "make stages")


# ─────────────────────────── 一条指令的旅程 ───────────────────────────
@gen("pipe1_journey")
def pipe1_journey(pg, pos, kw, cap):
    """一张长图：journey.s 里的 lw a2, 8(a1)，五个周期里各在哪里、带着什么。数值全部取自仿真记录。"""
    d = view("journey", save=["build/journey.pipe", "build/journey.hex"])
    log = {c["t"]: c for c in map(pipeview.parse, d["files"]["build/journey.pipe"].read_text().split("\n")) if c}
    me = next(r for r in d["rows"] if short(r["text"]).startswith("lw a2"))
    at = {s: t for t, s in me["stages"].items()}
    i = rvsim.decode(me["insn"])
    c = {s: log[at[s]][s] for s in STAGES}
    pc, a1, alu, data = me["pc"], int(c["EX"][2], 16), int(c["EX"][4], 16), int(c["WB"][3], 16)
    # 图上写的每一步都和记录对一遍
    ok = (list(at) == STAGES and (a1 + i.imm) & 0xffffffff == alu and int(c["MEM"][2], 16) == alu and int(c["MEM"][3], 16) == data
          and int(c["ID"][2], 16) == a1 and int(c["WB"][2], 16) == i.rd == 12 and i.rs1 == 11 and data == 33)
    if not ok:
        return pg.error(f"pipe1_journey：记录和预想的不一样：{at} {c}")
    h32 = lambda v: f"0x{v:02x}"                                       # noqa: E731
    ph, gap, top = 190, 34, 34
    f = Fig(860, top + 5 * ph + 4 * gap + 8)
    f.text(4, 12, f"主角：lw a2, 8(a1)，地址 {h32(pc)}，机器码 {me['insn']:08x}", 14, weight=700, anchor="start")
    say = {"IF": ("取指", ["PC 指着它的地址，存储器", "把这个字送出来。加法器", "同时算好了下一个地址。"]),
           "ID": ("译码", ["译码器认出它是取数指令；", "寄存器堆按编号读出 a1；", "立即数是 8。"]),
           "EX": ("执行", ["ALU 做一次加法：", "基地址加上偏移，", "得到要访问的地址。"]),
           "MEM": ("访存", ["拿着地址去读数据存储器，", "当个周期就读到了内容。", "这是它唯一一次碰存储器。"]),
           "WB": ("写回", ["把读到的数写进 a2。", "写哪个寄存器，是它自己", "一路带过来的编号。"])}
    saved = {"IF": ("IF/ID", [("pc", h32(pc)), ("insn", f"{me['insn']:08x}")]),
             "ID": ("ID/EX", [("ctrl", "取数、要写回"), ("rd", f"{i.rd}（a2）"), ("imm", str(i.imm)), ("rs1_data", h32(a1))]),
             "EX": ("EX/MEM", [("ctrl", "取数、要写回"), ("rd", f"{i.rd}（a2）"), ("result", h32(alu))]),
             "MEM": ("MEM/WB", [("ctrl", "要写回"), ("rd", f"{i.rd}（a2）"), ("wb_data", str(data))]),
             "WB": ("寄存器堆", [("a2", str(data))])}
    for k, s in enumerate(STAGES):
        y, role = top + k * (ph + gap), ROLE[s]
        f.rect(1, y, 858, ph, "f-paper", 10, 'stroke-width="1.2"')
        f.rect(1, y, 8, ph, f"b-{role}", 4, 'stroke-width="0"')
        f.text(24, y + 22, f"第 {at[s]} 个周期", 12, "f-ink2", anchor="start")
        f.text(24, y + 46, f"{s} {say[s][0]}", 17, f"t-{role}", weight=700, anchor="start")
        for j, line in enumerate(say[s][1]):
            f.text(24, y + 76 + j * 21, line, 12.5, "f-ink", anchor="start")
        # 中间：这一段里的零件和真实的数
        X, Y = 226, y + 14
        if s == "IF":
            p = f.reg(X, Y + 28, 78, 46, "PC", h32(pc), size=13)
            m = f.box(X + 142, Y + 22, 110, 58, "指令存储器", role="mem", size=13)
            f.wire(p.r, "h", X + 141, role="data")
            f.wire(m.r, "h", 610, role="data", width=2.4)
            f.text(X + 318, Y + 38, f"{me['insn']:08x}", 12, "t-data", mono=True, weight=700)
            f.text(X + 110, Y + 98, f"PC + 4 = {h32(pc + 4)}，下一个周期取它", 12, "f-ink2")
        elif s == "ID":
            f.text(X + 4, Y + 51, f"{me['insn']:08x}", 11, "t-data", mono=True, weight=700, anchor="start", over=True)
            f.wire((X, Y + 62), "h", X + 76, role="data", arrow=False)
            for j, (nm, out, ro) in enumerate((("译码器", "取数、要写回", "ctl"), ("寄存器堆", f"读 a1，得到 {h32(a1)}", "seq"), ("立即数生成", str(i.imm), "comb"))):
                yy = Y + 4 + j * 40
                f.wire((X + 76, Y + 62), "v", yy + 16, "h", X + 105, role="data")
                b = f.box(X + 106, yy, 96, 32, nm, role=ro, size=12.5)
                f.wire(b.r, "h", 610, role="ctl" if j == 0 else "data", width=2.4)
                f.text(X + 214, yy + 5, out, 12, "t-ctl" if j == 0 else "t-data", anchor="start", weight=700)
        elif s == "EX":
            a = f.alu(X + 142, Y + 8, w=74, h=104)
            f.text(X + 60, a["a"][1], f"rs1_data = {h32(a1)}", 12, "t-data", weight=700)
            f.text(X + 60, a["b"][1], f"imm = {i.imm}", 12, "t-data", weight=700)
            f.wire((X + 124, a["a"][1]), "h", X + 141, role="data")
            f.wire((X + 124, a["b"][1]), "h", X + 141, role="data")
            f.wire(a["o"], "h", 610, role="data", width=2.4)
            f.text(X + 300, a["o"][1] - 14, f"{h32(a1)} + {i.imm} = {h32(alu)}", 12, "t-data", weight=700)
        elif s == "MEM":
            m = f.box(X + 142, Y + 14, 110, 80, "数据存储器", role="mem", size=13)
            f.wire((X + 40, m.cy), "h", X + 141, role="data")
            f.text(X + 84, m.cy - 14, f"地址 {h32(alu)}", 12, "t-data", weight=700)
            f.wire(m.r, "h", 610, role="data", width=2.4)
            f.text(X + 318, m.cy - 14, f"读到 {data}", 12, "t-data", weight=700)
        else:
            f.wire((X + 40, Y + 40), "h", 610, role="seq", width=2.4)
            f.text(X + 190, Y + 26, f"wb_data = {data}", 12, "t-seq", weight=700)
            f.wire((X + 40, Y + 80), "h", 610, role="ctl", width=2.4)
            f.text(X + 190, Y + 66, f"写寄存器 {i.rd} 号，也就是 a2", 12, "t-ctl", weight=700)
        # 右边：时钟沿到来时存进哪里
        title, items = saved[s]
        r2 = "gold" if k < 4 else "seq"
        f.rect(612, y + 12, 232, ph - 24, f"f-{r2}", 8, 'stroke-width="1.6"')
        f.text(728, y + 30, "时钟沿：" + ("存进 " + title if k < 4 else "写进寄存器堆"), 13, f"t-{r2}", weight=700)
        for j, (nm, v) in enumerate(items):
            f.text(704, y + 56 + j * 24, nm, 12, "f-ink2", anchor="end", mono=True, weight=600)
            f.text(716, y + 56 + j * 24, v, 12.5, "f-ink", anchor="start", mono=v.isascii(), weight=700)
        # 下边一排：这个周期里五段各是谁
        t = at[s]
        for j, st in enumerate(STAGES):
            who = next((q for q in d["rows"] if q["stages"].get(t) == st), None)
            name = " ".join(short(who["text"]).replace(",", "").split()[:2]) if who else "空"
            x = X + j * 76
            mine = who is me
            f.text(x + 36, y + ph - 42, st, 11, f"t-{role}" if mine else "f-dim", mono=True, weight=700 if mine else None)
            f.rect(x, y + ph - 34, 72, 24, f"f-{role}" if mine else "f-io", 5, f'stroke-width="{1.8 if mine else 1}"' + ("" if mine else ' opacity=".75"'))
            f.text(x + 36, y + ph - 22, name, 11, f"t-{role}" if mine else "f-ink2", mono=name.isascii(), weight=700 if mine else None)
        if k < 4:
            f.wire((728, y + ph - 12), "v", y + ph + gap / 2, "h", X + 14, "v", y + ph + gap + (10 if k != 1 else 6), role="gold", width=2.2)
            f.text(470, y + ph + gap / 2 - 9, f"下一个周期，{STAGES[k + 1]} 段看到的就是 {title} 里的这些", 11.5, "t-gold", weight=600)
    return drawn(pg, f, "pipe1_journey", cap, "pipe1_journey", "make pipe-journey")
