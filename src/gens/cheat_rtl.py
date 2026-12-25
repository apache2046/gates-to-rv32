"""附录《可综合写法速查》的生成器：例子和它综合成的元件、错误写法对照、运算符实测表、价钱表、顶部的索引。

每条命令只登记它真正用到的文件（scope），改验证那一页的例子时，这里的几十次综合不会重跑。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import markup
import runner
from genlib import escape, gen

LAB = "labs/cheat"
_MEMO: dict[str, object] = {}


def _json(cmd: str, scope: list[str]):
    """运行一条打印 JSON 的命令；同一次构建里只解析一遍。"""
    if cmd not in _MEMO:
        res = runner.run(cmd, LAB, scope=scope)
        text = res.out
        start = min((i for i in (text.find("["), text.find("{")) if i >= 0), default=-1)
        if res.rc or start < 0:
            res.forget()
            raise RuntimeError(f"`{cmd}` 返回 {res.rc}\n{text[-1200:]}")
        _MEMO[cmd] = json.loads(text[start:])
    return _MEMO[cmd]


def _made() -> dict[str, dict]:
    rows = _json("python3 -B made.py --json --fpga", [f"{LAB}/rtl", f"{LAB}/made.py", "tools/svcells.py"])
    return {r["module"]: r for r in rows}


def _say() -> dict[str, dict]:
    rows = _json("python3 -B say.py --json", [f"{LAB}/bad", f"{LAB}/rtl/mux2.sv", f"{LAB}/say.py", f"{LAB}/made.py", "tools/svcells.py"])
    return {r["name"]: r for r in rows}


def _wrong() -> dict[str, list[str]]:
    if "wrong" not in _MEMO:
        res = runner.run("make -s wrong", LAB, scope=[f"{LAB}/bad", f"{LAB}/fixed", f"{LAB}/tb/tb_bad.sv", f"{LAB}/rtl/mux2.sv"])
        rows = [t.split("|") for t in res.out.split("\n") if t.count("|") == 3]
        if res.rc or not rows:
            res.forget()
            raise RuntimeError(f"make wrong 返回 {res.rc}\n{res.out[-800:]}")
        _MEMO["wrong"] = {r[0]: r[1:] for r in rows}
    return _MEMO["wrong"]


# ───────────────────────── 元件和资源怎么写成文字 ─────────────────────────
UNIT = [("lut", "LUT"), ("carry", "进位"), ("ff", "触发器"), ("bram", "块 RAM"), ("lutram", "LUT RAM"), ("dsp", "乘法块")]
BOARD = {"ice40": "iCE40", "ecp5": "ECP5"}


def _cell(c: dict) -> str:
    dims = ([f"{c['width']} 位"] if c["width"] else []) + ([f"{c['ways']} 路"] if c.get("ways") else [])
    return f'<span>{escape(c["name"])}{" <i>" + "，".join(dims) + "</i>" if dims else ""} × {c["count"]}</span>'


def _mem(m: dict) -> str:
    parts = [f"{m['rd']} 个{'同步' if m['sync'] else '异步'}读口"]
    if m["sync"] and m["wr"]:
        parts.append("同一拍读写同一地址：" + ("读到什么都行" if m["collide"] == "随便" else "读到" + m["collide"]))
    if m["wr"]:
        parts.append(f"{m['wr']} 个写口")
    if m["init"]:
        parts.append("带初值")
    kind = "存储器" if m["wr"] else "只读存储器"
    return f'<span>{kind} <i>{m["depth"]} × {m["width"]} 位</i>：{"，".join(parts)}</span>'


def _res(d: dict) -> str:
    """资源一栏。ECP5 上把几只 LUT4 拼成大 LUT 的选择器（PFUMX、L6MUX21）不单列，说明见正文。"""
    return "".join(f"<span>{name} {d[k]}</span>" for k, name in UNIT if d.get(k)) or "<span>不占资源</span>"


def _res_text(d: dict) -> str:
    return " · ".join(f"{name} {d[k]}" for k, name in UNIT if d.get(k)) or "不占资源"


def _made_line(r: dict, boards: list[str]) -> str:
    cells = "".join(_cell(c) for c in r["cells"] if c["type"] != "$mem_v2") + "".join(_mem(m) for m in r.get("mem", []))
    out = f'<b>综合成</b>{cells or "<span>只有连线，没有元件</span>"}'
    for b in boards:
        out += f"<b>{BOARD[b]}</b>{_res(r[b])}"
    return f'<p class="made">{out}</p>'


# ───────────────────────── 例子 ─────────────────────────
@gen("cheat_rtl")
def cheat_rtl(pg, pos, kw, cap):
    """@gen cheat_rtl skid fpga=ice40 :: 想要的电路，一句话。标题、整个模块、Yosys 的回答。pkg= 再带上一个包。"""
    name = pos[0]
    r = _made().get(name)
    if r is None or r.get("error"):
        return pg.error(f"cheat_rtl {name}：{(r or {}).get('error', '没有这个模块')}")
    if r.get("warnings"):
        return pg.error(f"cheat_rtl {name}：Yosys 有警告 {r['warnings'][0]}")
    boards = {"": [], "ice40": ["ice40"], "ecp5": ["ecp5"], "both": ["ice40", "ecp5"]}[kw.get("fpga", "")]
    for item in filter(None, kw.get("want", "").split(";")):              # 正文里引用的数字在这里核对：ice40.ff=27
        path, _, val = item.partition("=")
        where, key = path.split(".")
        got = r["mem"][0][key] if where == "mem" else r[where].get(key, 0)
        if str(got) != val:
            return pg.error(f"cheat_rtl {name}：正文写 {path} 是 {val}，实测是 {got}")
    pre = ""
    if "pkg" in kw:
        pre = markup.d_code(pg, ["noln"], {"file": f"{LAB}/rtl/{kw['pkg']}.sv", "from": r"^package", "to": r"^endpackage"}, "")
    code = markup.d_code(pg, ["noln"], {"file": f"{LAB}/rtl/{name}.sv", "from": rf"^module {name}\b", "to": r"^endmodule"}, "")
    return f'<h4 id="c-{name}">{markup.inline(cap, pg)}</h4>{pre}<div class="cheat">{code}{_made_line(r, boards)}</div>'


@gen("cheat_rtl_ff")
def cheat_rtl_ff(pg, pos, kw, cap):
    """一张表列出一家子小例子：核心几行、Yosys 认成什么、什么时候用。每个参数是 模块名="什么时候用"。"""
    rows = []
    for name, when in kw.items():
        r = _made().get(name)
        if r is None:
            return pg.error(f"cheat_rtl_ff：没有模块 {name}")
        text = (runner.ROOT / LAB / "rtl" / f"{name}.sv").read_text(encoding="utf-8")
        body = text[text.index(");\n") + 3:text.rindex("endmodule")].strip("\n")
        body = "\n".join(re.sub(r"\s*//.*", "", t[4:]) for t in body.split("\n") if t.strip())
        made = "、".join(f'{escape(c["name"])}（{c["width"]} 位）' for c in r["cells"])
        rows.append(f'<tr id="c-{name}"><td><pre class="mini"><code>{markup.highlight(body, "sv")}</code></pre></td><td>{made}</td><td>{markup.inline(when, pg)}</td></tr>')
    return ('<div class="tbl"><table><thead><tr><th>写法</th><th>Yosys 认成</th><th>什么时候用</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>")


# ───────────────────────── 顶部的索引 ─────────────────────────
@gen("cheat_rtl_index")
def cheat_rtl_index(pg, pos, kw, cap):
    """扫一遍书稿，把每个例子的标题收成一张表，按节分组，带筛选框。"""
    made, sec, rows, n = _made(), "", [], 0
    for t in Path(pg.ch["src"]).read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^#\s+(.*?)\s*(\{#[\w-]+\})?$", t)
        if m:
            sec = m.group(1)
            continue
        found = []
        m = re.match(r"^@gen cheat_rtl (\w+).*? :: (.*)$", t)
        if m:
            found = [(m.group(1), m.group(2))]
        elif t.startswith("@gen cheat_rtl_ff "):
            found = [(k, {"dff_plain": "寄存器，什么控制都没有", "dff_en": "带使能的寄存器", "dff_rst": "同步复位的寄存器，复位值任意", "dff_rst_en": "同步复位加使能",
                          "dff_arst": "异步复位的寄存器"}.get(k, k)) for k in re.findall(r"(\w+)=\"", t)]
        for name, title in found:
            if sec:
                rows.append(f'<tr class="grp"><td colspan="3"><b>{escape(markup.plain(sec))}</b></td></tr>')
                sec = ""
            n += 1
            rows.append(f'<tr><td><a href="#c-{name}">{escape(markup.plain(title))}</a></td><td><code>{name}</code></td><td>{escape(_res_text(made[name]["ice40"]))}</td></tr>')
    return ('<div class="filter"><input type="text" id="wantfind" placeholder="想要什么电路？比如：计数、最低位的 1、FIFO、复位" autocomplete="off" spellcheck="false">'
            f"<span>共 {n} 个例子</span></div>"
            '<div class="tbl want" id="wantlist"><table><thead><tr><th>想描述的电路</th><th>例子</th><th>在 iCE40 上占多少</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>" + _CSS + """<script>(function(){var i=document.getElementById('wantfind'),box=document.getElementById('wantlist');function f(){
var w=i.value.trim().toLowerCase().split(/\\s+/).filter(Boolean),g=null,n=0;box.querySelectorAll('tbody tr').forEach(function(r){
if(r.className==='grp'){if(g)g.style.display=n?'':'none';g=r;n=0;return;}var s=r.textContent.toLowerCase(),ok=w.every(function(x){return s.indexOf(x)>=0;});r.style.display=ok?'':'none';n+=ok;});
if(g)g.style.display=n?'':'none';}i.addEventListener('input',f);})();</script>""")


_CSS = """<style>
.want { max-height: 420px; overflow-y: auto; } .want thead th { position: sticky; top: 0; } .want td { padding-top: 4.5px; padding-bottom: 4.5px; } .want td:last-child { color: var(--ink2); font-size: 13.4px; white-space: nowrap; }
.want tr.grp td { background: var(--paper2); color: var(--ink3); font-size: 12.8px; }
.cheat { margin-top: 10px; } .cheat .made { margin: 0; } .cheat .made b:not(:first-child) { margin-left: 8px; }
#params + .tbl code { white-space: nowrap; }
pre.mini { margin: 0; font-size: 12.6px; line-height: 1.55; } .evt td:first-child { white-space: nowrap; } .evt td:nth-child(2) { font-family: var(--mono); font-weight: 650; white-space: nowrap; }
.evt tr.grp td { background: var(--paper2); color: var(--ink2); font-size: 13.4px; font-weight: 600; font-family: var(--font); white-space: normal; }
.badrep td:first-child { white-space: nowrap; font-weight: 650; width: 7.5em; } .badrep td { font-size: 13.8px; } .badrep .quiet { color: var(--ink3); }
.vs .code { margin: 0; } .vs .code pre { font-size: 12.2px; padding-left: 14px; padding-right: 10px; }
</style>"""


# ───────────────────────── 语言本身：逐个算给你看 ─────────────────────────
@gen("cheat_rtl_eval")
def cheat_rtl_eval(pg, pos, kw, cap):
    """@gen cheat_rtl_eval ops only="a =|s ="：跑 lang/ops.sv，把“式子、得到、为什么”排成表。only 挑其中几段（按段标题开头）。"""
    name = pos[0]
    res = runner.run(f"make -s lang-{name}", LAB, scope=[f"{LAB}/lang"])
    if res.rc:
        return pg.error(f"make lang-{name} 返回 {res.rc}\n{res.out[-800:]}")
    want = [w for w in kw.get("only", "").split("|") if w]
    rows, keep, n = [], not want, 0
    for t in res.out.split("\n"):
        if t.startswith("#"):
            keep = not want or any(t[1:].startswith(w) for w in want)
            if keep:
                head = re.sub(r"([a-z]+(?:\[\w+\])* = [^，（）]+)", r"`\1`", t[1:])       # a = 4'b0110 这类套上反引号
                rows.append(f'<tr class="grp"><td colspan="3">{markup.inline(head, pg)}</td></tr>')
            continue
        p = t.split("\t")
        if keep and len(p) == 3:
            n += 1
            rows.append(f'<tr><td><code>{escape(p[0])}</code></td><td>{escape(p[1])}</td><td>{markup.inline(_code_words(p[2]), pg)}</td></tr>')
    if not n:
        return pg.error(f"cheat_rtl_eval {name}：没有取到任何一行（only={want}）")
    return f'<div class="tbl evt"><table><thead><tr><th>写法</th><th>得到</th><th>为什么</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def _code_words(s: str) -> str:
    """说明里的代码片段（logic [7:0] mem [4] 这类）套上反引号。"""
    return re.sub(r"(logic(?: ?\[[^\]]+\])+ \w+(?: ?\[[^\]]+\])*|\[\d+(?::\d+)?\]|(?<![\w`])>>>|(?<![\w`>])>>(?!>)|===|a != 0|1 << n)", r"`\1`", s)


@gen("cheat_rtl_types")
def cheat_rtl_types(pg, pos, kw, cap):
    res = runner.run("make -s lang-types", LAB, scope=[f"{LAB}/lang"])
    use = {"logic": "设计里的一切信号", "logic [7:0]": "设计里的向量", "logic signed [7:0]": "要按有符号算的数", "reg": "老写法，等于 `logic`；不代表寄存器",
           "wire": "确实有几个驱动者的线，比如双向引脚", "bit": "测试台、覆盖率计数", "bit [7:0]": "同上", "byte": "测试台：字节流、字符", "int": "测试台：循环变量、计数",
           "integer": "老写法，等于四种取值的 `int`", "longint": "测试台：64 位计数、时间"}
    rows = [t.split("\t") for t in res.out.split("\n") if t.count("\t") == 4]
    if res.rc or len(rows) < 8:
        return pg.error(f"cheat_rtl_types：{res.out[-500:]}")
    body = "".join(f"<tr><td><code>{escape(a)}</code></td><td>{escape(c)}</td><td><b>{escape(b)}</b></td><td>{escape(e)}</td><td>{escape(d)}</td><td>{markup.inline(use.get(a, ''), pg)}</td></tr>"
                   for a, b, c, d, e in rows)
    return ('<div class="tbl"><table><thead><tr><th>类型</th><th>位数</th><th>声明之后是</th><th>装进 <code>x</code></th><th>符号</th><th>用在哪</th></tr></thead><tbody>' + body + "</tbody></table></div>")


@gen("cheat_rtl_price")
def cheat_rtl_price(pg, pos, kw, cap):
    rows = _json("python3 -B price.py --json", [f"{LAB}/price.py"])
    base = {w: next(r for r in rows if r["name"] == "none")[w]["ns"] for w in ("w8", "w32")}

    def cell(r, w):
        ns = r[w]["ns"]
        mhz = 1000 / ns
        return f'<td class="r">{r[w]["lut"]}</td><td class="r">{ns:.1f}</td><td class="r">{mhz:.0f}</td>'

    def words(t):
        head, _, code = t.partition("：")
        return f"{escape(head)}：<code>{escape(code)}</code>" if code else escape(t)
    body = "".join(f'<tr><td>{words(r["text"])}</td>{cell(r, "w8")}{cell(r, "w32")}</tr>' for r in rows)
    t = {r["name"]: r["w32"] for r in rows}
    if "ks32" in kw and int(kw["ks32"]) != t["ks"]["lut"]:
        return pg.error(f"cheat_rtl_price：正文写 add_ks 是 {kw['ks32']} 个 LUT，实测 {t['ks']['lut']}")
    if base["w32"] > 5 or not (t["ks"]["lut"] > 3 * t["add"]["lut"] and t["ks"]["ns"] > t["add"]["ns"]) or not 3 < 1000 / t["div"]["ns"] < 9:
        return pg.error(f"cheat_rtl_price：正文里的说法和实测对不上：{t}")
    return ('<div class="tbl"><table><thead><tr><th></th><th class="r">8 位：LUT</th><th class="r">周期 ns</th><th class="r">MHz</th><th class="r">32 位：LUT</th>'
            f'<th class="r">周期 ns</th><th class="r">MHz</th></tr></thead><tbody>{body}</tbody></table></div>')


# ───────────────────────── 错误写法 ─────────────────────────
def _body(folder: str, name: str) -> str:
    """模块体去掉外壳；`default_nettype 这样写在模块外面的行也留着。"""
    lines = (runner.ROOT / LAB / folder / f"{name}.sv").read_text(encoding="utf-8").rstrip("\n").split("\n")
    out = [t for t in lines if t.startswith("`default_nettype none")]
    a, b = next(i for i, t in enumerate(lines) if t == ");"), next(i for i, t in enumerate(lines) if t == "endmodule")
    out += [t[4:] if t.startswith("    ") else t for t in lines[a + 1:b]]
    return "\n".join(out).strip("\n")


def _quote(said: list[str]) -> str:
    if not said:
        return '<span class="quiet">没有意见</span>'
    text = re.sub(r"^bad/\w+\.sv:\d+: (error|warning): ", "", said[0])
    return f'<code class="msg">{escape(text)}</code>'


@gen("cheat_rtl_bad")
def cheat_rtl_bad(pg, pos, kw, cap):
    """左边错的，右边对的；下面是三件工具的原话、综合成什么、同样的输入各得到什么。quiet=1：书稿说“没有工具提醒”，这里核对。"""
    name = pos[0]
    r = _say().get(name)
    if r is None:
        return pg.error(f"cheat_rtl_bad：没有 bad/{name}.sv")
    said = [t for t in ("icarus", "verilator", "yosys") if r[t]["said"]]
    if bool(int(kw.get("quiet", "0"))) == bool(said):
        return pg.error(f"cheat_rtl_bad {name}：书稿写 quiet={kw.get('quiet', '0')}，实际出声的是 {said}")
    rel = f"../{LAB}"
    left = markup.code_block(_body("bad", name), "sv", f"bad/{name}.sv", href=f"{rel}/bad/{name}.sv")
    right = markup.code_block(_body("fixed", name), "sv", f"fixed/{name}.sv", href=f"{rel}/fixed/{name}.sv")
    pg.stats["code"] += 2
    rows = [("Icarus", ("不肯编译：" if not r["icarus"]["ok"] else "") + _quote(r["icarus"]["said"])), ("Verilator", _quote(r["verilator"]["said"])),
            ("Yosys", ("不肯综合：" if not r["yosys"]["ok"] else "") + _quote(r["yosys"]["said"]))]
    if r["yosys"]["made"]:
        rows.append(("综合成", escape(r["yosys"]["made"])))
    w = _wrong().get(name)
    if w:
        rows.append(("仿真", f"{escape(w[0])}：错的那份得到 <b>{escape(w[1])}</b>，改好的得到 <b>{escape(w[2])}</b>"))
    body = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in rows)
    return (f'<div class="vs bad"><div class="col"><p><b>错</b></p>{left}</div><div class="col"><p><b>对</b></p>{right}</div></div>'
            f'<div class="tbl badrep"><table><tbody>{body}</tbody></table></div>')


@gen("cheat_rtl_badmap")
def cheat_rtl_badmap(pg, pos, kw, cap):
    """十几种错误写法 × 三件工具：谁会出声。参数是 名字="说法"。silent= 是书稿里写的“没人出声”的个数。"""
    say, wrong, rows, silent = _say(), _wrong(), [], 0
    names = {k: v for k, v in kw.items() if k not in ("silent", "unseen")}
    unseen = kw.get("unseen", "").split(",")                              # 数值不同，但那时没有人看
    if set(names) != set(say):
        return pg.error(f"cheat_rtl_badmap：书稿里列的和 bad/ 里的不一致：{set(names) ^ set(say)}")
    for name, title in names.items():
        r = say[name]
        marks = "".join('<td class="ok">✓</td>' if r[t]["said"] else '<td class="no">✗</td>' for t in ("icarus", "verilator", "yosys"))
        silent += not any(r[t]["said"] for t in ("icarus", "verilator", "yosys"))
        seen = '<td class="ok">✓</td>' if name in wrong and wrong[name][1] != wrong[name][2] and name not in unseen else '<td class="na">—</td>'
        rows.append(f'<tr><td><a href="#bad-{name}">{markup.inline(title, pg)}</a></td>{marks}{seen}</tr>')
    if silent != int(kw["silent"]):
        return pg.error(f"cheat_rtl_badmap：三件工具都不出声的有 {silent} 种，书稿写的是 {kw['silent']}")
    return ('<div class="tbl sup"><table><thead><tr><th>错误写法</th><th>Icarus<small>-Wall</small></th><th>Verilator<small>-Wall</small></th><th>Yosys<small>综合</small></th>'
            f'<th>测试台<small>看得出来</small></th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


@gen("cheat_rtl_nosyn")
def cheat_rtl_nosyn(pg, pos, kw, cap):
    rows = _json("python3 -B say.py --nosyn --json", [f"{LAB}/nosyn", f"{LAB}/say.py", f"{LAB}/made.py", "tools/svcells.py"])
    bad = [r["name"] for r in rows if r["got"] != r["want"]]
    if bad:
        return pg.error(f"cheat_rtl_nosyn：Yosys 的反应和文件里写的不一样：{bad}")
    cls = {"收下": "na", "警告": "half", "报错": "no"}
    body = ""
    for r in rows:
        said = f'<br><code class="msg">{escape(re.sub(r"^ERROR: ?", "", r["said"][0]))}</code>' if r["said"] else ""
        body += (f'<tr><td><pre class="mini"><code>{markup.highlight(r["code"], "sv")}</code></pre></td><td class="{cls[r["got"]]}"><b>{r["got"]}</b></td>'
                 f'<td>{markup.inline(r["why"], pg)}{said}</td></tr>')
    return f'<div class="tbl nosyn"><table><thead><tr><th>写在设计里</th><th>Yosys</th><th>结果</th></tr></thead><tbody>{body}</tbody></table></div>'
