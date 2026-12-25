"""附录《工具命令与特性支持矩阵》的生成器。

命令、报错、坑、改写、保留字都由 labs/cheat 里的脚本真的跑一遍再排版；支持矩阵取自 labs/sv_features/matrix.json。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import markup
import runner
from genlib import data_block, escape, gen
from gens.cheat_rtl import LAB, _json

C = f"{LAB}/cmds"
SIM = f"{LAB}/sim.py"
SRC = [f"{LAB}/rtl", f"{LAB}/verif", f"{LAB}/formal", f"{LAB}/lang", f"{LAB}/bugs", f"{LAB}/bad"]


def _mini(code: str, lang: str = "sv") -> str:
    return f'<pre class="mini"><code>{markup.highlight(code, lang)}</code></pre>'


# ───────────────────────── 命令 ─────────────────────────
def _cmds(name: str) -> list[dict]:
    return _json(f"python3 -B cmds.py {name} --json", [SIM, f"{LAB}/cmds.py", f"{C}/{name}.txt", f"{C}/in", *SRC])[name]


@gen("toolref_cmds")
def toolref_cmds(pg, pos, kw, cap):
    """@gen toolref_cmds yosys：cmds/yosys.txt 里的每条命令，说明，和它真的打印出来的几行。"""
    name, body = pos[0], ""
    for i, r in enumerate(_cmds(name)):
        if not r["ok"]:
            return pg.error(f"toolref_cmds {name}：{r['cmd']}\n{r['why']}")
        out = "\n".join(dict.fromkeys(r["out"]))                                # 重复的行只留一次
        note = "".join(f"<p>{markup.inline(t, pg)}</p>" for t in r["text"]) + (f'<p class="rc">退出码 {r["rc"]}</p>' if r["rc"] else "")
        body += (f'<div class="cm" id="cmd-{name}-{i}"><pre class="c"><code>{escape(r["cmd"])}</code></pre>' + (f'<pre class="o">{escape(out)}</pre>' if out.strip() else "") + f'<div class="n">{note}</div></div>')
    return f'<div class="cms">{body}</div>'


@gen("toolref_index")
def toolref_index(pg, pos, kw, cap):
    """全部命令的索引，带筛选框。次序跟着书稿里 @gen toolref_cmds 出现的次序。"""
    rows, n, title = [], 0, ""
    for t in Path(pg.ch["src"]).read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^##\s+(.*?)\s*\{#[\w-]+\}$", t)
        if m:
            title = m[1]
        g = re.match(r"^@gen toolref_cmds (\w+)", t)
        if not g:
            continue
        rows.append(f'<tr class="grp"><td colspan="2"><b>{markup.inline(title, pg)}</b></td></tr>')
        for i, r in enumerate(_cmds(g[1])):
            n += 1
            say = re.split(r"(?<=[。：])", r["text"][0])[0].rstrip("：。") if r["text"] else ""
            short = r["cmd"] if len(r["cmd"]) < 64 else r["cmd"][:60] + " …"
            rows.append(f'<tr><td><a href="#cmd-{g[1]}-{i}">{markup.inline(say, pg)}</a></td><td><code>{escape(short)}</code></td></tr>')
    return ('<div class="filter"><input type="text" id="wantfind" placeholder="想做什么，或者记得哪个参数？比如：波形、覆盖率、-y、反汇编" autocomplete="off" spellcheck="false">'
            f"<span>共 {n} 条命令</span></div>"
            '<div class="tbl want" id="wantlist"><table><thead><tr><th>做什么</th><th>命令</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>" + _CSS
            + """<script>(function(){var i=document.getElementById('wantfind'),box=document.getElementById('wantlist');function f(){
var w=i.value.trim().toLowerCase().split(/\\s+/).filter(Boolean),g=null,n=0;box.querySelectorAll('tbody tr').forEach(function(r){
if(r.className==='grp'){if(g)g.style.display=n?'':'none';g=r;n=0;return;}var s=r.textContent.toLowerCase(),ok=w.every(function(x){return s.indexOf(x)>=0;});r.style.display=ok?'':'none';n+=ok;});
if(g)g.style.display=n?'':'none';}i.addEventListener('input',f);})();</script>""")


# ───────────────────────── 报错 ─────────────────────────
@gen("toolref_msgs")
def toolref_msgs(pg, pos, kw, cap):
    tool = pos[0]
    rows = _json(f"python3 -B msgs.py {tool} --json", [SIM, f"{LAB}/msgs.py", f"{LAB}/msgs/{tool}", f"{LAB}/rtl"])
    body = ""
    for r in rows:
        if not r["ok"]:
            return pg.error(f"toolref_msgs {tool}/{r['name']}：没有引出那句话\n{r['out']}")
        said = "<br>".join(escape(x) for x in r["said"].split("\n"))
        stop = "" if tool == "verilator" else ("停下" if r["stops"] else "接着做")
        body += (f'<tr><td><code class="msg">{said}</code><details><summary>引出它的代码</summary>{_mini(r["code"])}</details></td>'
                 + (f"<td>{stop}</td>" if tool != "verilator" else "") + f'<td>{markup.inline(r["mean"], pg)}</td><td>{markup.inline(r["cure"], pg)}</td></tr>')
        pg.stats["code"] += 1
    return ('<div class="tbl msgs"><table><thead><tr><th>它说的话</th>' + ("" if tool == "verilator" else "<th></th>") + f"<th>意思</th><th>怎么办</th></tr></thead><tbody>{body}</tbody></table></div>")


@gen("toolref_says")
def toolref_says(pg, pos, kw, cap):
    """@gen toolref_says pnr：cmds/say_pnr.txt 里每条命令引出一句典型的话；说明的第一行是意思，第二行是怎么办。"""
    body = ""
    for r in _cmds(f"say_{pos[0]}"):
        if not r["ok"]:
            return pg.error(f"toolref_says {pos[0]}：{r['cmd']}\n{r['why']}")
        if not r["text"]:                                                      # 没有说明的，只是给后面的命令做准备
            continue
        said = [re.sub(r"\s{2,}", " ", re.sub(r"^SBY +[\d:]+ \[[^\]]*\] ", "", x)).strip() for x in r["out"]]
        said = "<br>".join(escape(x) for x in dict.fromkeys(said))
        body += (f'<tr><td><code class="msg">{said}</code><details><summary>引出它的命令</summary><pre class="mini">{escape(r["cmd"])}</pre></details></td>'
                 f'<td>{"停下" if r["rc"] else "接着做"}</td><td>{markup.inline(r["text"][0], pg)}</td><td>{markup.inline(r["text"][1], pg)}</td></tr>')
    return f'<div class="tbl msgs"><table><thead><tr><th>它说的话</th><th></th><th>意思</th><th>怎么办</th></tr></thead><tbody>{body}</tbody></table></div>'


# ───────────────────────── 坑 ─────────────────────────
HOW = {"崩溃": "工具自己异常退出", "算错": "收下了，结果不对，没有提示", "不认": "报错，不往下做", "只警告": "说一句，就照错的做下去"}


@gen("toolref_traps")
def toolref_traps(pg, pos, kw, cap):
    """@gen toolref_traps how="崩溃|算错"：traps/ 里这几种现象的坑，左边踩进去，右边绕开。"""
    rows = _json("python3 -B traps.py --json", [SIM, f"{LAB}/traps.py", f"{LAB}/traps"])
    want, out = kw["how"].split("|"), ""
    for r in sorted(rows, key=lambda r: (want.index(r["how"]) if r["how"] in want else 9, ("Icarus", "Verilator", "Yosys").index(r["tool"]))):
        if not r["ok"]:
            return pg.error(f"toolref_traps {r['name']}：记的是{r['how']}，这次是{r['got']}；绕开以后{r['fixed']}")
        if r["how"] not in want:
            continue
        left = markup.code_block(r["bad"], "sv", f"traps/bad/{r['name']}.sv", href=f"../{LAB}/traps/bad/{r['name']}.sv")
        if r["bad"] == r["good"]:
            right = f'<p>代码一个字不改，编译时加上 <code>{escape(r["flag"])}</code>。</p>'
        else:
            right = markup.code_block(r["good"], "sv", f"traps/ok/{r['name']}.sv", href=f"../{LAB}/traps/ok/{r['name']}.sv")
        pg.stats["code"] += 2
        said = f'<p class="said"><code class="msg">{escape(r["said"])}</code></p>' if r["said"] else ""
        out += (f'<div class="trap" id="trap-{r["name"]}"><h4><span class="who">{r["tool"]} · {r["how"]}</span> {markup.inline(r["say"], pg)}</h4>{said}'
                f'<p>绕开：{markup.inline(r["cure"], pg)}。</p>'
                f'<details><summary>两份代码</summary><div class="pit">{left}</div><div class="way">{right}</div></details></div>')
    return out


@gen("toolref_trapmap")
def toolref_trapmap(pg, pos, kw, cap):
    rows = _json("python3 -B traps.py --json", [SIM, f"{LAB}/traps.py", f"{LAB}/traps"])
    body = ""
    for how, what in HOW.items():
        n = {t: [r for r in rows if r["how"] == how and r["tool"] == t] for t in ("Icarus", "Verilator", "Yosys")}
        cells = "".join("<td>" + "<br>".join(f'<a href="#trap-{r["name"]}">{markup.inline(re.split(r"[，：。]", r["say"])[0], pg)}</a>' for r in n[t]) + "</td>" for t in n)
        body += f"<tr><td><b>{how}</b><br><small>{what}</small></td>{cells}</tr>"
    return f'<div class="tbl tmap"><table><thead><tr><th></th><th>Icarus</th><th>Verilator</th><th>Yosys（自带的前端）</th></tr></thead><tbody>{body}</tbody></table></div>'


# ───────────────────────── 断言：收下却算错 ─────────────────────────
@gen("toolref_sva")
def toolref_sva(pg, pos, kw, cap):
    rows = _json("python3 -B rewrites.py --json", [SIM, f"{LAB}/rewrites.py", f"{LAB}/verif/sva_rewrite.sv", "labs/sv_features/sva_fuzz.py", "labs/sv_features/sva_ref.py", "labs/sv_features/sva_forms.txt"])
    if len(rows) != int(kw["n"]) or not all(r["ok"] for r in rows):
        return pg.error(f"toolref_sva：{len(rows)} 种，书稿写 {kw['n']} 种；对不上的：{[r['name'] for r in rows if not r['ok']]}")
    body = ""
    for r in rows:
        ex = re.sub(r"\s{2,}", "\n", r["example"].split("应在")[0].strip())
        want, got = re.search(r"应在第 \[(.*?)\] 拍报告，实际在第 \[(.*?)\] 拍", r["example"]).groups()
        say = f"应在第 {want} 拍报告" if want else "不该报告"
        say += f"，实际第 {got} 拍" if got else "，实际没有"
        body += (f'<tr><td>{_mini(r["form"])}<details><summary>最小的反例</summary><pre class="mini">{escape(ex)}</pre>{say}</details></td>'
                 f'<td>{_mini(r["code"])}</td><td>{escape(r["how"])}</td></tr>')
    return f'<div class="tbl svaw"><table><thead><tr><th>收下了，结论不对</th><th>改成</th><th>办法</th></tr></thead><tbody>{body}</tbody></table></div>'


# ───────────────────────── 版本 ─────────────────────────
@gen("toolref_ivbug")
def toolref_ivbug(pg, pos, kw, cap):
    """三份 Icarus 对同一组写法的测量。现在用的这一份每次构建都重新量，另外两份是存下来的记录。"""
    keep = json.loads((runner.ROOT / LAB / "ivbug" / "record.json").read_text(encoding="utf-8"))
    now = _json("python3 -B ivbug/ivbug.py --json", [f"{LAB}/ivbug/ivbug.py"])
    now = now if isinstance(now, dict) else {"rows": now}
    pinned = next(r for r in keep if "1285" in r["version"])
    if [r["bad"] for r in now["rows"]] != [r["bad"] for r in pinned["rows"]] or any(r["bad"] for r in pinned["rows"]):
        return pg.error("toolref_ivbug：现在用的 Icarus 和记录里的不一样")
    cols = [("14.0，2026-11-24 的合集<small>这本书用的</small>", pinned), ("14.0，2026-12-24 的合集<small>新了一个月</small>", next(r for r in keep if "1708" in r["version"])),
            ("13.0<small>稳定版</small>", next(r for r in keep if r["version"].startswith("13.0")))]
    if [r["bad"] for r in cols[1][1]["rows"]][:3] != [int(x) for x in kw["bad"].split(",")]:
        return pg.error("toolref_ivbug：正文里的三个数和记录对不上")
    body = ""
    for i, r in enumerate(pinned["rows"]):
        cells = "".join(f'<td class="{"no" if c["rows"][i]["bad"] else "ok"}">{c["rows"][i]["bad"] or "0"}</td>' for _, c in cols)
        form = re.sub(r"(always_comb|always @[*]|assign|sum.[^ ]+]|case .sum.2:0..)", r"`\1`", r["form"])
        body += f'<tr><td>{markup.inline(form, pg)}</td>{cells}</tr>'
    return ('<div class="tbl sup"><table><thead><tr><th>写法（两万组随机输入，数算错几次）</th>' + "".join(f"<th>{t}</th>" for t, _ in cols) + f"</tr></thead><tbody>{body}</tbody></table></div>")


# ───────────────────────── 保留字 ─────────────────────────
@gen("toolref_keywords")
def toolref_keywords(pg, pos, kw, cap):
    rows = [r for r in _json("python3 -B keywords.py --json", [SIM, f"{LAB}/keywords.py"]) if not r["slang"]]
    free = [r["name"] for r in rows if r["yosys"]]
    if len(rows) != int(kw["n"]) or len(free) != int(kw["yosys"]):
        return pg.error(f"toolref_keywords：实测 {len(rows)} 个保留字，Yosys 放过 {len(free)} 个")
    return '<p class="kws">' + "".join(f'<code class="{"slip" if r["yosys"] else ""}">{r["name"]}</code>' for r in rows) + "</p>"


# ───────────────────────── 支持矩阵 ─────────────────────────
TOOL = [("iverilog", "Icarus", "仿真"), ("verilator", "Verilator", "仿真"), ("lint", "Verilator", "--lint-only"), ("yosys", "Yosys", "自带的前端"), ("yosys_slang", "Yosys", "slang 前端"), ("slang", "slang", "只检查")]
GROUP = {"d": "设计", "t": "测试台：数据与过程", "p": "进程、同步与时序", "c": "类", "r": "随机与约束", "v": "功能覆盖率", "a": "断言", "s": "系统接口与结构"}
MARK = {"ok": ("ok", "✓"), "accept": ("na", "读入"), "reject": ("no", "✗"), "wrong": ("wr", "算错"), "crash": ("wr", "崩溃"), "hang": ("wr", "不停")}


def _matrix() -> dict:
    return json.loads((runner.ROOT / "labs/sv_features/matrix.json").read_text(encoding="utf-8"))


@gen("toolref_matrix")
def toolref_matrix(pg, pos, kw, cap):
    """175 行 × 6 列。点一行，展开每件工具的原话和测它的那段代码。"""
    m = _matrix()
    feats = m["features"]
    if len(feats) != int(kw["n"]):
        return pg.error(f"toolref_matrix：矩阵里有 {len(feats)} 项，书稿写的是 {kw['n']} 项")
    rows, last, data = "", "", {}
    for f in feats:
        if f["group"] != last:
            last = f["group"]
            rows += f'<tr class="grp" data-g="{last}"><td colspan="7">{GROUP[last]}</td></tr>'
        cells = ""
        for key, _, _ in TOOL:
            r = f["results"].get(key, {"status": "reject"})
            cls, text = ("na", "—") if f["kind"] == "sim" and key.startswith("yosys") else MARK[r["status"]]      # 综合工具本来就不读测试台
            cells += f'<td class="{cls}">{text}</td>'
        rows += f'<tr class="ft" data-id="{f["id"]}" id="f-{f["id"]}" tabindex="0"><td>{escape(f["title"])}</td>{cells}</tr>'
        src = runner.ROOT / "labs/sv_features/features" / f"{f['id']}.sv"
        data[f["id"]] = {"why": {k: f["results"][k]["note"] for k, _, _ in TOOL if f["results"].get(k, {}).get("note")}, "src": src.read_text(encoding="utf-8").strip("\n")}
    head = "".join(f"<th>{a}<small>{b}</small></th>" for _, a, b in TOOL)
    opts = "".join(f'<option value="{v}">{t}</option>' for v, t in (("", "全部"), ("both", "Icarus 和 Verilator 都行"), ("noiv", "Icarus 不行"), ("noys", "设计部分，Yosys 自带的前端不行"), ("wrong", "有工具算错"), ("none", "没有一件能跑")))
    return ('<div class="filter"><input type="text" id="mxfind" placeholder="找一种写法，比如：队列、inside、fork、cross" autocomplete="off" spellcheck="false">'
            f'<select id="mxsel" aria-label="筛选">{opts}</select><span id="mxn">共 {len(feats)} 项</span></div>'
            f'<div class="tbl sup mx" id="mx"><table><thead><tr><th>写法（点开看代码和原话）</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>' + data_block("mxdata", data) + _MXJS)


@gen("toolref_sums")
def toolref_sums(pg, pos, kw, cap):
    """正文里引用的合计数：设计类、测试台类里各工具通过几项。want="design.iverilog.ok=27;…" 核对不上就报错，返回空。"""
    m, count = _matrix(), {}
    for f in m["features"]:
        for k, r in f["results"].items():
            key = f"{f['kind']}.{k}.{r['status']}"
            count[key] = count.get(key, 0) + 1
    count["design"] = sum(f["kind"] == "design" for f in m["features"])
    count["bench"] = len(m["features"]) - count["design"]
    for item in kw["want"].split(";"):
        key, _, val = item.partition("=")
        if count.get(key, 0) != int(val):
            return pg.error(f"toolref_sums：正文写 {key} 是 {val}，矩阵里是 {count.get(key, 0)}")
    return ""


_MXJS = """<script>(function(){var D=JSON.parse(document.getElementById('mxdata').textContent),T={iverilog:'Icarus',verilator:'Verilator',lint:'Verilator --lint-only',yosys:'Yosys 自带的前端',yosys_slang:'Yosys + slang',slang:'slang'};
var find=document.getElementById('mxfind'),sel=document.getElementById('mxsel'),box=document.getElementById('mx'),num=document.getElementById('mxn');
function st(r,i){return r.cells[i].className;}
var K={'':function(){return true;},both:function(r){return st(r,1)==='ok'&&st(r,2)==='ok';},noiv:function(r){return st(r,1)!=='ok';},noys:function(r){return r.dataset.id[0]==='d'&&st(r,4)!=='ok';},
wrong:function(r){return !!r.querySelector('td.wr');},none:function(r){return !r.querySelector('td.ok');}};
function f(){var w=find.value.trim().toLowerCase().split(/\\s+/).filter(Boolean),k=K[sel.value],g=null,n=0,all=0;
box.querySelectorAll('tr.more').forEach(function(r){r.remove();});
box.querySelectorAll('tbody tr').forEach(function(r){if(r.className==='grp'){if(g)g.style.display=n?'':'none';g=r;n=0;return;}
var s=(r.cells[0].textContent+' '+r.dataset.id).toLowerCase(),ok=k(r)&&w.every(function(x){return s.indexOf(x)>=0;});r.style.display=ok?'':'none';if(ok){n++;all++;}});
if(g)g.style.display=n?'':'none';num.textContent='显示 '+all+' 项';}
function open(r){var nx=r.nextElementSibling;if(nx&&nx.classList.contains('more')){nx.remove();return;}
var d=D[r.dataset.id],t=document.createElement('tr'),c=document.createElement('td');t.className='more';c.colSpan=7;
Object.keys(d.why).forEach(function(k){var p=document.createElement('p'),b=document.createElement('b'),q=document.createElement('code');b.textContent=T[k]+'：';q.textContent=d.why[k];p.appendChild(b);p.appendChild(q);c.appendChild(p);});
var pre=document.createElement('pre');pre.textContent=d.src;c.appendChild(pre);t.appendChild(c);r.after(t);}
box.addEventListener('click',function(e){var r=e.target.closest('tr.ft');if(r)open(r);});
box.addEventListener('keydown',function(e){if(e.key==='Enter'){var r=e.target.closest('tr.ft');if(r)open(r);}});
find.addEventListener('input',f);sel.addEventListener('change',f);})();</script>"""

_CSS = """<style>
.want { max-height: 420px; overflow-y: auto; } .want thead th { position: sticky; top: 0; } .want td { padding-top: 4.5px; padding-bottom: 4.5px; } .want td:last-child { font-size: 12.6px; }
.want tr.grp td { background: var(--paper2); color: var(--ink3); font-size: 12.8px; }
pre.mini { margin: 0; font-size: 12.4px; line-height: 1.55; overflow-x: auto; } .msg { font-size: 12.2px; }
.cms { border: 1px solid var(--line); border-radius: 10px; background: var(--paper); margin: 16px 0 22px; overflow: hidden; }
.cm { padding: 10px 16px 9px; border-top: 1px solid var(--line2); } .cm:first-child { border-top: 0; }
.cm pre { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; } .cm pre.c { font-size: 13px; line-height: 1.6; } .cm pre.c code::before { content: "$ "; color: var(--copper); font-weight: 700; }
.cm pre.o { font-size: 12px; line-height: 1.55; color: var(--ink2); background: var(--code-bg); border-left: 3px solid var(--line); padding: 4px 10px; margin: 5px 0 2px; }
.cm .n p { margin: 3px 0 0; font-size: 14.6px; line-height: 1.7; } .cm .n .rc { color: var(--hot); font-size: 13px; }
.msgs td { font-size: 13.8px; } .msgs th:first-child { width: 42%; } .msgs details, .svaw details { font-size: 12.8px; margin-top: 5px; } .msgs summary, .svaw summary, .trap summary { cursor: pointer; color: var(--ink3); } .msgs details pre, .svaw details pre { margin: 6px 0; }
.trap { border-top: 1px solid var(--line2); padding: 12px 0 8px; } .trap h4 { margin: 0 0 4px; font-size: 15.4px; } .trap p { margin: 4px 0; } .trap .who { display: inline-block; font-size: 12px; font-weight: 650; color: var(--copper-ink); background: var(--copper-bg); border-radius: 5px; padding: 0 7px; margin-right: 6px; }
.trap .pit, .trap .way { border-left: 4px solid var(--hot); border-radius: 6px; margin: 10px 0; } .trap .way { border-color: var(--mem); } .trap .code { margin: 0; } .trap .code pre { font-size: 12.4px; } .trap .way > p { padding: 4px 12px; } .trap details { font-size: 13.4px; }
.tmap td { font-size: 13.4px; } .tmap small { color: var(--ink3); }
.msgs table, .svaw table { table-layout: fixed; width: 100%; } .msgs pre.mini, .svaw pre.mini { white-space: pre-wrap; overflow-wrap: anywhere; } .msgs td { overflow-wrap: anywhere; }
.msgs th:nth-child(2):nth-last-child(3) { width: 5.8em; } .msgs td:nth-child(2):nth-last-child(3) { white-space: nowrap; } .svaw td { font-size: 13.4px; } .svaw th:first-child { width: 31%; } .svaw th:nth-child(2) { width: 47%; }
.kws { display: flex; flex-wrap: wrap; gap: 6px 8px; } .kws code { padding: 1px 8px; } .kws code.slip { box-shadow: inset 0 0 0 1px var(--hot); }
.mx tr.ft { cursor: pointer; } .mx tr.ft:hover td:first-child { color: var(--link); } .mx td.wr { color: #fff; background: var(--hot); } :root[data-theme="dark"] .mx td.wr { color: #1a1210; }
.mx tr.more td { text-align: left; font-weight: 400; background: var(--paper2); } .mx tr.more p { margin: 3px 0; font-size: 13px; } .mx tr.more pre { margin: 8px 0 4px; font-size: 12.2px; line-height: 1.5; white-space: pre-wrap; }
.filter select { font: 14px var(--font); padding: 8px 10px; border-radius: 10px; border: 1px solid var(--line); background: var(--paper); color: var(--ink); }
.sup th small { font-weight: 500; }
</style>"""
