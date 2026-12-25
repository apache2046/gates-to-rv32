"""附录《验证写法速查》的生成器：几张实测的表、不严的测试台、断言菜谱、形式验证的结果、顶部的索引。

数据全部来自 labs/cheat 里的脚本：verif.py（仿真）、recipes.py（断言）、prove.py（形式验证）。
"""
from __future__ import annotations

import re
from pathlib import Path

import markup
import runner
from genlib import escape, gen
from gens.cheat_rtl import LAB, _code_words, _json

V = f"{LAB}/verif"
SIM = [f"{LAB}/sim.py", f"{LAB}/verif.py"]


def _table(what: str, scope: list[str]):
    return _json(f"python3 -B verif.py {what} --json", [*SIM, *scope])


def _where() -> dict[str, dict]:
    return _table("where", [V, f"{LAB}/rtl/fifo.sv", f"{LAB}/rtl/counter.sv", f"{LAB}/lang/show.svh"])


def _recipes() -> list[dict]:
    return _json("python3 -B recipes.py --json", [f"{LAB}/sim.py", f"{LAB}/recipes.py", f"{V}/recipes_sva.sv", f"{V}/recipes_reg.sv"])


def _code(s: str, lang: str = "sv") -> str:
    return f'<pre class="mini"><code>{markup.highlight(s, lang)}</code></pre>'


# ───────────────────────── 逐个算、逐个等、逐个打印 ─────────────────────────
@gen("cheat_verif_show")
def cheat_verif_show(pg, pos, kw, cap):
    """@gen cheat_verif_show wait heads="写法|几时往下走|说明"：跑 verif/show/wait.sv，把制表符隔开的输出排成表。"""
    name = pos[0]
    res = runner.run(f"make -s show-{name}", LAB, scope=[f"{V}/show/{name}.sv", f"{LAB}/lang/show.svh"])
    heads = kw["heads"].split("|")
    if res.rc:
        return pg.error(f"make show-{name} 返回 {res.rc}\n{res.out[-800:]}")
    rows, n = [], 0
    for t in res.out.split("\n"):
        if t.startswith("#") and "\t" not in t:
            head = re.sub(r"((?:[a-z]+(?:\[\w+\])* = [^，（）；]+)|(?:(?:int|string|logic)[^；，]*?;))", r"`\1`", t[1:])
            rows.append(f'<tr class="grp"><td colspan="{len(heads)}">{markup.inline(head, pg)}</td></tr>')
            continue
        p = t.split("\t")
        if len(p) != len(heads):
            continue
        n += 1
        value = escape(p[1])
        if name == "print":                                                   # 空格也是打印出来的，要看得见
            value = value.replace(" ", '<i class="sp">␣</i>')
        rest = "".join(f"<td>{markup.inline(_code_words(x), pg)}</td>" for x in p[2:])
        rows.append(f"<tr><td><code>{escape(p[0])}</code></td><td>{value}</td>{rest}</tr>")
    if n < 4:
        return pg.error(f"cheat_verif_show {name}：只取到 {n} 行")
    return f'<div class="tbl evt"><table><thead><tr>{"".join(f"<th>{escape(h)}</th>" for h in heads)}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


@gen("cheat_verif_drive")
def cheat_verif_drive(pg, pos, kw, cap):
    why = ["输入在两个上升沿正中间改，25 ns 那个沿看到的一定是新值", "和设计里的触发器一样，先算好，等这一刻的最后才改，25 ns 那个沿看到旧值",
           "沿已经过去了才改，看到旧值", "**竞争**：触发器和测试台在同一刻一个读、一个写，谁先谁后没有规定"]
    rows, race = "", 0
    for r, w in zip(_table("drive", [f"{V}/drive.sv"]), why):
        same = r["iv"] == r["vl"]
        race += not same
        cell = "".join(f'<td class="c">{r[t][0]}</td>' for t in ("iv", "vl"))
        rows += f'<tr{"" if same else " class=hotrow"}><td><code>{escape(r["code"])}</code></td>{cell}<td>{markup.inline(w, pg)}</td></tr>'
    if race != 1:
        return pg.error(f"cheat_verif_drive：两个仿真器不一样的有 {race} 种，书稿按 1 种写的")
    return ('<div class="tbl drv"><table><thead><tr><th>改输入的写法</th><th class="c">Icarus：25 ns 收到</th><th class="c">Verilator：25 ns 收到</th><th>为什么</th></tr></thead>'
            f"<tbody>{rows}</tbody></table></div>")


@gen("cheat_verif_stops")
def cheat_verif_stops(pg, pos, kw, cap):
    """怎样结束 × 两个仿真器：还往不往下走、退出码、打印了什么。"""
    rows = _table("stops", [f"{V}/stops.sv"])
    if not rows[2]["prompt"] or (rows[4]["iv"]["rc"], rows[4]["vl"]["rc"]) != (0, 1):
        return pg.error("cheat_verif_stops：$stop 或 $error 的行为和书稿写的不一样")
    body = ""
    for r in rows:
        cells = ""
        for t in ("iv", "vl"):
            c = r[t]
            said = re.sub(r"^(\[\d+\] )", "", c["said"])
            bad = ("ERROR" in said and c["rc"] == 0)
            cells += (f'<td{" class=hotcell" if bad else ""}>{"接着跑" if c["on"] else "停"}，退出码 <b>{c["rc"]}</b>' + (f'<br><code class="msg">{escape(said)}</code>' if said else "") + "</td>")
        body += f'<tr><td>{_code(r["code"]) if r["code"] else "什么都不写"}</td>{cells}</tr>'
    return f'<div class="tbl stp"><table><thead><tr><th>写法</th><th>Icarus（<code>vvp -n</code>）</th><th>Verilator</th></tr></thead><tbody>{body}</tbody></table></div>'


@gen("cheat_verif_readmem")
def cheat_verif_readmem(pg, pos, kw, cap):
    """文件的七种样子 × 三件工具：说了什么、存储器里最后是什么。"""
    def words(m: list[str]) -> str:
        return " ".join(re.sub(r"^0+(?=.)", "", w) if set(w) != {"x"} else "x" for w in m)
    rows = _table("readmem", [f"{V}/readmem.sv", f"{V}/hex"])
    by = {r["file"]: r for r in rows}
    if by["c_style"]["iv"]["said"] or "x11" not in words(by["c_style"]["iv"]["mem"]) or by["missing"]["iv"]["rc"] or by["typo"]["ys"]["said"]:
        return pg.error("cheat_verif_readmem：0x、文件不存在或打错字的结果和书稿写的不一样")
    good = by["ok"]
    body = ""
    for r in rows:
        cells = ""
        for t in ("iv", "vl", "ys"):
            c = r[t]
            said = re.sub(r"\$readmem\w*\([^)]*\): |\$readmemh: |verif/hex/\w+\.hex:0: ", "", c["said"])
            quiet_wrong = not said and r["file"] in ("short", "long", "wide", "typo", "c_style") and not (t == "vl" and r["file"] == "c_style")
            out = f'<code class="msg">{escape(said)}</code><br>' if said else ""
            out += f"<code>{escape(words(c['mem']))}</code>" if c["mem"] else f"不往下走，退出码 {c['rc']}"
            cells += f'<td{" class=hotcell" if quiet_wrong else ""}>{"" if said or not quiet_wrong else "一声不响："}{out}</td>'
        body += f"<tr><td>{escape(r['what'])}</td>{cells}</tr>"
    assert good["iv"]["mem"][2] == "x" * 8
    return f'<div class="tbl rdm"><table><thead><tr><th>文件</th><th>Icarus</th><th>Verilator</th><th>Yosys</th></tr></thead><tbody>{body}</tbody></table></div>'


@gen("cheat_verif_random")
def cheat_verif_random(pg, pos, kw, cap):
    rows = _table("random", [f"{V}/show/random.sv", f"{V}/rnd.svh"])
    own = rows[2]
    if not (own["iv"] == own["vl"] == own["vl5"]) or rows[0]["iv"] == rows[0]["vl"] or rows[0]["vl"] == rows[0]["vl5"]:
        return pg.error("cheat_verif_random：哪几串相同、哪几串不同，和书稿写的不一样")

    def cell(s):
        return "<br>".join(escape(" ".join(p)) for p in zip(*[iter(s.split(" "))] * 2)) if s.count(" ") == 3 else escape(s)
    body = "".join(f'<tr><td><code>{escape(r["code"])}</code></td><td class="mono">{cell(r["iv"])}</td><td class="mono">{cell(r["vl"])}</td><td class="mono">{cell(r["vl5"])}</td><td>{escape(r["why"])}</td></tr>'
                   for r in rows)
    return ('<div class="tbl rnd"><table><thead><tr><th>写法</th><th>Icarus</th><th>Verilator</th><th>Verilator，<br>加 <code>+verilator+seed+5</code></th><th></th></tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


@gen("cheat_verif_waves")
def cheat_verif_waves(pg, pos, kw, cap):
    rows = _table("waves", [f"{V}/dump.sv", f"{LAB}/rtl/fifo.sv"])
    text = {"all": ("$dumpvars(0, dump);", "这一层和下面的每一层"), "top": ("$dumpvars(1, dump);", "只有这一层"), "dut": ("$dumpvars(0, dump.dut);", "只有被测电路里面"),
            "last": ("#19_000 $dumpvars(0, dump);", "到最后 1000 ns 才开始记")}
    if any(r["mem"] for r in rows) or not rows[0]["bytes"] > 10 * rows[1]["bytes"]:
        return pg.error("cheat_verif_waves：数组进了波形，或者 FST 没有小到十分之一")
    body = ""
    for r in rows:
        code, what = text[r["scope"]]
        if r["fst"]:
            what = "同上，运行时加 <code>-fst</code>，写成 FST"
        body += f'<tr><td><code>{escape(code)}</code></td><td>{what}</td><td class="r">{r["bytes"] / 1000:.1f} KB</td><td class="r">{r["vars"] if r["vars"] is not None else "—"}</td></tr>'
    return f'<div class="tbl"><table><thead><tr><th>写法</th><th>记哪些</th><th class="r">文件</th><th class="r">信号</th></tr></thead><tbody>{body}</tbody></table></div>'


# ───────────────────────── 不严的测试台 ─────────────────────────
def _weak() -> dict[str, dict]:
    return _table("weak", [f"{V}/weak", f"{V}/strong", f"{V}/broken", f"{LAB}/rtl/counter.sv", f"{LAB}/rtl/stage.sv", f"{LAB}/rtl/hs_reg.sv", f"{LAB}/rtl/skid.sv", f"{LAB}/fixed/avg.sv",
                           f"{LAB}/bugs/skid_forgets_spare.sv"])


def _said(s: str, broken: bool, show_rc: bool) -> str:
    """一格：测试台说了什么。标红的是说错了的：有错的电路放过去了，或者正确的电路被冤枉。"""
    word, rc = s.split("/")
    right = word == ("FAIL" if broken else "PASS") and not (show_rc and broken and rc == "0")
    return f'<td class="{"ok" if right else "no"}">{word}{f"<small>退出码 {rc}</small>" if show_rc else ""}</td>'


@gen("cheat_verif_weakmap")
def cheat_verif_weakmap(pg, pos, kw, cap):
    """名字="毛病"：不严的和改好的测试台，各遇到正确的、有错的电路时说什么。"""
    rows, body = _weak(), ""
    if set(kw) != set(rows):
        return pg.error(f"cheat_verif_weakmap：书稿里列的和 verif/weak 里的不一致：{set(kw) ^ set(rows)}")
    for n, title in kw.items():
        r = rows[n]
        if not r["ok"]:
            return pg.error(f"cheat_verif_weakmap {n}：{r}")
        cells = "".join(_said(r[k], k.endswith("broken"), n == "exitcode") for k in ("weak_good", "weak_broken", "strong_good", "strong_broken"))
        body += f'<tr><td><a href="#weak-{n}">{markup.inline(title, pg)}</a></td>{cells}</tr>'
    return ('<div class="tbl sup weak"><table><thead><tr><th>毛病</th><th>不严的<small>电路正确</small></th><th>不严的<small>电路有错</small></th><th>改好的<small>电路正确</small></th>'
            f'<th>改好的<small>电路有错</small></th></tr></thead><tbody>{body}</tbody></table></div>')


@gen("cheat_verif_weak")
def cheat_verif_weak(pg, pos, kw, cap):
    """@gen cheat_verif_weak eqx from="正则" to="正则"：左边不严的，右边改好的，只取说明问题的那几行。"""
    name, out = pos[0], []
    for side in ("weak", "strong"):
        lines = (runner.ROOT / V / side / f"{name}.sv").read_text(encoding="utf-8").split("\n")
        a = next((i for i, t in enumerate(lines) if re.search(kw["from"], t)), None)
        b = next((i for i, t in enumerate(lines) if a is not None and i >= a and re.search(kw["to"], t)), None)
        if a is None or b is None:
            return pg.error(f"cheat_verif_weak {name}：{side} 里没有 {kw['from']} … {kw['to']}")
        cut = lines[a:b + 1]
        pad = min(len(t) - len(t.lstrip()) for t in cut if t.strip())
        out.append(markup.code_block("\n".join(t[pad:] for t in cut), "sv", f"{side}/{name}.sv", href=f"../{V}/{side}/{name}.sv"))
        pg.stats["code"] += 1
    return f'<div class="vs bad"><div class="col"><p><b>放过了错误</b></p>{out[0]}</div><div class="col"><p><b>抓得住</b></p>{out[1]}</div></div>'


# ───────────────────────── 断言菜谱 ─────────────────────────
CW, RH, NAME = 21, 19, 74                                   # 一格多宽、一行多高、名字占多宽


def _strip(r: dict, wave: dict[str, str], at: int | None, title: str) -> str:
    """一小段波形：每格一个周期。at 是断言报告的那个周期。数据就是 recipes.py 核对过的那一段。"""
    n = len(next(iter(wave.values())))
    h = 17 + RH * len(wave) + 3
    out = [f'<svg class="mw" viewBox="0 0 {NAME + n * CW + 4} {h}" width="{NAME + n * CW + 4}" height="{h}" role="img" aria-label="{escape(title)}">']
    if at is not None:
        out.append(f'<rect x="{NAME + at * CW}" y="0" width="{CW}" height="{h}" rx="3" class="hit"/>')
    for i in range(n):
        out.append(f'<text x="{NAME + (i + .5) * CW:.1f}" y="12" class="{"no hot" if i == at else "no"}">{i}</text>')
    for k, (sig, vals) in enumerate(wave.items()):
        top, bot = 17 + k * RH + 3, 17 + (k + 1) * RH - 3
        out.append(f'<text x="{NAME - 7}" y="{bot - 1.5}" class="nm">{escape(sig)}</text>')
        if r["width"][sig] == 1:
            d, last = "", None
            for i, v in enumerate(vals):
                y, x = (top if v == "1" else bot), NAME + i * CW
                d += (f"M{x} {y}" if last is None else f"V{y}" if v != last else "") + f"H{x + CW}"
                last = v
            out.append(f'<path d="{d}" class="ln"/>')
        else:
            i = 0
            while i < n:
                j = i
                while j < n and vals[j] == vals[i]:
                    j += 1
                x0, x1 = NAME + i * CW, NAME + j * CW
                out.append(f'<rect x="{x0 + .8}" y="{top}" width="{x1 - x0 - 1.6}" height="{bot - top}" rx="2" class="bus"/><text x="{(x0 + x1) / 2:.1f}" y="{bot - 2}" class="vl">{vals[i]}</text>')
                i = j
    return "".join(out) + "</svg>"


@gen("cheat_verif_recipes")
def cheat_verif_recipes(pg, pos, kw, cap):
    """@gen cheat_verif_recipes group="握手与应答"：这一组的每条规矩一张卡片。"""
    rows = [r for r in _recipes() if r["group"] == kw["group"]]
    if not rows:
        return pg.error(f"cheat_verif_recipes：没有这一组：{kw['group']}")
    out = []
    for r in rows:
        if not r["ok"]:
            return pg.error(f"cheat_verif_recipes {r['name']}：两种写法对不上")
        good, bad = _strip(r, r["good"], None, "符合规矩的一段"), _strip(r, r["bad"], r["at"], f"违反规矩的一段，第 {r['at']} 个周期报告")
        out.append(f'<div class="rcp" id="r-{r["name"]}"><h4>{markup.inline(r["title"], pg)}</h4>{_code(r["sva"])}'
                   f'<div class="two"><figure>{good}<figcaption>符合</figcaption></figure><figure>{bad}<figcaption>违反，在第 {r["at"]} 个周期报告</figcaption></figure></div>'
                   f'<details><summary>寄存器写法：Icarus 和 Yosys 也认</summary>{_code(r["reg"])}</details></div>')
        pg.stats["code"] += 2
    return "".join(out)


# ───────────────────────── 形式验证 ─────────────────────────
FORMAL = [f"{LAB}/sim.py", f"{LAB}/prove.py", f"{LAB}/formal"]


@gen("cheat_verif_proofs")
def cheat_verif_proofs(pg, pos, kw, cap):
    st = _json("python3 -B prove.py stream --json", [*FORMAL, *(f"{LAB}/rtl/{x}.sv" for x in ("hs_reg", "skid", "fifo")), *(f"{LAB}/bugs/{x}.sv" for x in ("skid_forgets_spare", "fifo_ignores_full", "fifo_rptr_ignores_empty"))])
    ar = _json("python3 -B prove.py arb --json", [*FORMAL, f"{LAB}/rtl/arb_rr.sv", f"{LAB}/bugs/arb_rr_mask_only_winner.sv"])
    body = ""
    for n, r in {**st, **ar}.items():
        if "prove" in r:
            if any(r[t]["got"] != "PASS" for t in ("bmc", "prove", "cover")):
                return pg.error(f"cheat_verif_proofs {n}：{r}")
            body += f'<tr><td><code>rtl/{n}.sv</code></td><td class="ok">{r["bmc"]["step"] + 1} 步之内没有反例</td><td class="ok">永远成立</td><td class="ok">都走得到</td><td></td></tr>'
        else:
            if r["bmc"]["got"] != "FAIL" or not r["bmc"]["line"]:
                return pg.error(f"cheat_verif_proofs {n}：{r}")
            body += f'<tr><td><code>bugs/{n}.sv</code></td><td class="no">第 {r["bmc"]["step"]} 步有反例</td><td></td><td></td><td>{_code(r["bmc"]["line"])}</td></tr>'
    return ('<div class="tbl prf"><table><thead><tr><th>电路</th><th><code>bmc</code></th><th><code>prove</code></th><th><code>cover</code></th><th>反例违反的是哪一条</th></tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


RESULT = {"PASS": ("ok", "PASS"), "FAIL": ("no", "FAIL"), "UNKNOWN": ("half", "UNKNOWN")}
TRICK = {
    # 名字：（毛病, 办法, 从 trick_*.sv 里取哪几行, 加之前那一格的说明, 加之后那一格的说明）
    "reset": ("刚开始就 FAIL，反例里寄存器的值很怪", "假设第 0 个周期在复位", ("`ifdef FIX", "`endif"), "从 cnt 大于 9 的状态开始", "从复位开始，查满 15 步"),
    "invariant": ("性质是对的，`mode prove` 却说 UNKNOWN", "补一条更强的性质，把走不到的状态排除掉", ("assert (cnt != 4'd12)", "assert (cnt <= 4'd9)"), "求解器假设自己在 11，下一步就到 12", "11 不满足第二条，不算数了"),
    "engine": ("不想自己找那条性质", "换一个会自己找的引擎：`[engines]` 里写 `abc pdr`", None, "`smtbmc`：和上一行一样", "`abc pdr`：不用加任何东西"),
    "depth": ("两份电路要走几步才对得上", "加深归纳的步数 `depth`", ("logic [3:0] a = 4'd0", "assert (a[3] == b[0])"), "`depth 2`：两条移位寄存器里还有不相干的旧内容", "`depth 5`：旧内容都移出去了"),
    "pick": ("存储器太大，给它做影子做不起", "任选一个地址，从头盯到尾", ("(* anyconst *)", "assert (rdata1"), "没有一直盯着那个地址读，坏内容藏得住", "加上 `assume (raddr1 == pick)`"),
    "shrink": ("错误藏在很多步之后，`bmc` 走不到", "把参数改小：`chparam -set MAX 5`", ("always_ff @(posedge clk) begin", "assert (cnt <= 10'(MAX))"), "`MAX = 1000`：20 步里什么也没发生", "`MAX = 5`：第 7 步就撞上了"),
    "assume": ("证明通过得太容易", "加一条 `cover`，看看该发生的事还发不发生得了", ("cnt >= 4'd5", "cover  (cnt == 4'd9)"), "电路明明有错，照样“证明”通过", "数到 9 都做不到：假设写过了头"),
}


@gen("cheat_verif_tricks")
def cheat_verif_tricks(pg, pos, kw, cap):
    res = _json("python3 -B prove.py tricks --json", [*FORMAL, f"{LAB}/rtl/regfile.sv"])
    if set(res) != set(TRICK):
        return pg.error(f"cheat_verif_tricks：{set(res) ^ set(TRICK)}")
    out = ""
    for n, (sick, cure, cut, before, after) in TRICK.items():
        r = res[n]
        if any(r[k]["got"] != r[k]["want"] for k in ("before", "after")):
            return pg.error(f"cheat_verif_tricks {n}：{r}")
        if n == "shrink" and r["after"]["step"] != 7:
            return pg.error(f"cheat_verif_tricks：书稿写第 7 步，实际第 {r['after']['step']} 步")
        code = ""
        if cut:
            lines = (runner.ROOT / LAB / "formal" / f"trick_{n}.sv").read_text(encoding="utf-8").split("\n")
            a = next(i for i, t in enumerate(lines) if cut[0] in t)
            b = next(i for i, t in enumerate(lines) if i >= a and cut[1] in t)
            part = [t for t in lines[a:b + 1] if not t.startswith(("`ifdef", "`endif", "`ifndef"))]
            pad = min(len(t) - len(t.lstrip()) for t in part if t.strip())
            code = markup.code_block("\n".join(t[pad:] for t in part), "sv", f"formal/trick_{n}.sv", href=f"../{LAB}/formal/trick_{n}.sv")
            pg.stats["code"] += 1

        def cell(k, why):
            cls, word = RESULT[r[k]["got"]]
            return f'<td class="{cls}"><b>{word}</b></td><td>{markup.inline(why, pg)}</td>'
        out += (f'<div class="trk" id="t-{n}"><h4>{markup.inline(sick, pg)}</h4><p>办法：{markup.inline(cure, pg)}。</p>{code}'
                f'<div class="tbl trr"><table><tbody><tr><td>没有它</td>{cell("before", before)}</tr><tr><td>有了它</td>{cell("after", after)}</tr></tbody></table></div></div>')
    return out


# ───────────────────────── 顶部的索引 ─────────────────────────
# 小节的 id → verif.py where 里的例子；写成文字的直接照抄
ON = {"skeleton": "counter", "print": "print", "when": "when", "wait": "wait", "fork": "fork", "timeout": "timeout", "queue": "queue", "assoc": "assoc", "files": "files", "fifo-score": "score", "ooo": "ooo",
      "bind": "rules", "class": "class", "covergroup": "class", "drive": "两个都行", "stop": "两个都行", "args": "两个都行", "random": "两个都行", "cover": "两个都行", "codecov": "Verilator",
      "waves": "两个都行", "kinds": "并发断言只有 Verilator", "sva": "Verilator", "wrapper": "sby", "tricks": "sby", "uvm": "Verilator", "cocotb": "两个都行"}


@gen("cheat_verif_index")
def cheat_verif_index(pg, pos, kw, cap):
    """扫一遍书稿的二级标题，加上每一条断言和每一种手法，收成一张带筛选框的表。"""
    where, sec, rows, n = _where(), "", [], 0
    bad = [k for k, r in where.items() if not r["ok"]]
    if bad:
        return pg.error(f"cheat_verif_index：这些例子的结果和 verif.py 里写的不一样：{bad}")

    def add(href, title, tools):
        nonlocal sec, n
        if sec:
            rows.append(f'<tr class="grp"><td colspan="2"><b>{escape(sec)}</b></td></tr>')
            sec = ""
        n += 1
        rows.append(f'<tr><td><a href="#{href}">{markup.inline(title, pg)}</a></td><td>{escape(tools)}</td></tr>')

    def tools(sid):
        if sid.startswith("weak-"):
            return "Icarus（要有 x）" if sid in ("weak-eqx", "weak-twostate") else "两个都行"
        v = ON.get(sid)
        if v in where:
            return {(True, True): "两个都行", (False, True): "Verilator", (True, False): "Icarus"}[where[v]["iv"], where[v]["vl"]]
        return v or ""
    for t in Path(pg.ch["src"]).read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^(##?)\s+(.*?)\s*\{#([\w-]+)\}$", t)
        if m and m[1] == "#":
            sec = markup.plain(m[2])
        elif m and m[3] not in ("want",):
            add(m[3], m[2], tools(m[3]))
        g = re.match(r'^@gen cheat_verif_recipes group="([^"]+)"', t)
        if g:
            for r in _recipes():
                if r["group"] == g[1]:
                    add(f"r-{r['name']}", r["title"], "SVA：Verilator；寄存器写法：都行")
        if t.startswith("@gen cheat_verif_tricks"):
            for k, v in TRICK.items():
                add(f"t-{k}", v[0], "sby")
    return ('<div class="filter"><input type="text" id="wantfind" placeholder="想做什么？比如：超时、随机、不许撤、x、覆盖率" autocomplete="off" spellcheck="false">'
            f"<span>共 {n} 条</span></div>"
            '<div class="tbl want" id="wantlist"><table><thead><tr><th>想做的事</th><th>哪个仿真器能跑</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>" + _CSS
            + """<script>(function(){var i=document.getElementById('wantfind'),box=document.getElementById('wantlist');function f(){
var w=i.value.trim().toLowerCase().split(/\\s+/).filter(Boolean),g=null,n=0;box.querySelectorAll('tbody tr').forEach(function(r){
if(r.className==='grp'){if(g)g.style.display=n?'':'none';g=r;n=0;return;}var s=r.textContent.toLowerCase(),ok=w.every(function(x){return s.indexOf(x)>=0;});r.style.display=ok?'':'none';n+=ok;});
if(g)g.style.display=n?'':'none';}i.addEventListener('input',f);})();</script>""")


_CSS = """<style>
.want { max-height: 420px; overflow-y: auto; } .want thead th { position: sticky; top: 0; } .want td { padding-top: 4.5px; padding-bottom: 4.5px; } .want td:last-child { color: var(--ink2); font-size: 13.4px; white-space: nowrap; }
.want tr.grp td { background: var(--paper2); color: var(--ink3); font-size: 12.8px; }
pre.mini { margin: 0; font-size: 12.6px; line-height: 1.55; overflow-x: auto; }
.evt td:first-child, .drv td:first-child { white-space: nowrap; } .evt td:nth-child(2) { font-family: var(--mono); font-weight: 650; white-space: nowrap; } .evt td:first-child code { white-space: pre; }
.evt tr.grp td { background: var(--paper2); color: var(--ink2); font-size: 13.4px; font-weight: 600; font-family: var(--font); white-space: normal; }
.evt .sp { font-style: normal; font-weight: 400; color: var(--ink3); opacity: .65; }
.hotrow td, .tbl td.hotcell { background: color-mix(in srgb, var(--hot) 7%, transparent); }
.stp td, .rdm td, .rnd td { font-size: 13.6px; } .stp td:first-child { white-space: nowrap; } .msg { font-size: 12px; } .rnd td.mono { font-family: var(--mono); font-size: 12.6px; white-space: nowrap; }
.rdm td:first-child { width: 8.5em; }
.weak td { font-size: 13.8px; }
.vs .code { margin: 0; } .vs .code pre { font-size: 12.2px; padding-left: 14px; padding-right: 10px; }
.rcp { border: 1px solid var(--line); border-radius: 10px; background: var(--paper); padding: 12px 16px 10px; margin: 14px 0; } .rcp h4 { margin: 0 0 6px; font-size: 15.4px; }
.rcp .two { display: flex; flex-wrap: wrap; gap: 6px 34px; margin: 10px 0 4px; } .rcp figure { margin: 0; } .rcp figcaption { font-size: 12.4px; color: var(--ink3); padding-left: 67px; }
.rcp details { margin-top: 4px; font-size: 13.4px; } .rcp summary { cursor: pointer; color: var(--ink2); } .rcp details pre { margin: 8px 0 4px; padding: 10px 14px; background: var(--code-bg); border: 1px solid var(--code-line); border-radius: 8px; }
.mw { display: block; } .mw .ln { fill: none; stroke: var(--wave-hi); stroke-width: 1.8; } .mw .bus { fill: var(--wave-bus-bg); stroke: var(--wave-bus); stroke-width: 1.1; } .mw .hit { fill: var(--wave-x-bg); }
.mw text { font-size: 11px; } .mw .no { fill: var(--ink3); text-anchor: middle; } .mw .hot { fill: var(--wave-x); font-weight: 700; } .mw .nm { fill: var(--fig-ink); text-anchor: end; font-family: var(--mono); } .mw .vl { fill: var(--fig-ink); text-anchor: middle; font-family: var(--mono); }
.prf td { font-size: 13.6px; } .prf .ok, .prf .no, .trr td:first-child { white-space: nowrap; } .prf td:last-child { width: 34%; } .prf pre.mini { white-space: pre-wrap; } .weak td small { display: block; font-weight: 500; } .prf .ok, .trr .ok { color: var(--mem); } .trr .half { color: var(--gold); } .trr td { font-size: 13.8px; } .trr td:first-child { width: 5em; color: var(--ink2); } .trr td:nth-child(2) { width: 6em; }
.trk { margin: 26px 0; } .trk h4 { margin-bottom: 4px; } .trk p { margin: 4px 0 10px; } .trk .code { margin: 10px 0; } .trk .tbl { margin: 10px 0; }
</style>"""
