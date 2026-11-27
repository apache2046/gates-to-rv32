"""Page markup → HTML for the book.

Block syntax
    # 标题 {#id}            section (h2, numbered) · ## h3 · ### h4
    段落、- 列表、1. 列表、| 表格 |、> 引言、``` 代码 ```
    @fig name :: 图注                     hand-made figure (src/figs)
    @wave vcd=… rows="clk q:dec" t0=0 t1=100 :: 图注      waveform from a VCD
    @sch src=a.sv top=a mode=rtl :: 图注   schematic by Yosys + netlistsvg
    @code file=… from="regex" to="regex"  excerpt of a real file
    @run cmd="make sim-mux2"              run it, show the captured output
    @widget name :: 标题                   interactive part (JS)
    @gen name args                        generated HTML (src/gens)
    ::: kind 标题 … :::                    note tip warn tool hist rule deep predict lab key quiz ex cols vs wide html
Inline syntax
    `code`  **粗体**  *强调*  ==高亮==  [文字](url)  [[c05]] [[c05#id|文字]]  {fig:name}
"""
from __future__ import annotations

import json
import re
import shlex
import sys
import textwrap
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runner  # noqa: E402
import sch  # noqa: E402
import wave  # noqa: E402
from env import ROOT  # noqa: E402
from hilite import highlight, lang_label, lang_of, term_line  # noqa: E402

CJK = r"⺀-鿿＀-￯　-〿"
SUFFIX_LANG = {".sv": "sv", ".svh": "sv", ".v": "v", ".vh": "v", ".s": "asm", ".S": "asm", ".c": "c", ".h": "c", ".cpp": "cpp",
               ".py": "py", ".mk": "make", ".ys": "ys", ".sby": "sby", ".json": "json", ".ld": "ld", ".pcf": "pcf", ".lpf": "pcf",
               ".hex": "text", ".txt": "text", ".tcl": "tcl", ".gtkw": "text"}
BOX_TAGS = {"note": "概念", "tip": "技巧", "warn": "陷阱", "tool": "工具", "hist": "小知识", "rule": "规则"}
SAFE_TAGS = r"sub|sup|br|kbd|b|i|u|small|wbr|span|abbr|s"


class Page:
    """Everything one page accumulates while it is rendered."""

    def __init__(self, book, ch: dict):
        self.book, self.ch = book, ch
        self.no = ch.get("no", "").lstrip("0") or ("0" if ch.get("no") else "")    # "05" → "5", "00" → "0"; appendices keep "A1"
        self.cwd = ch.get("dir", ".")
        self.fig_n = self.lab_n = self.sec_n = self.sub_n = self.ex_n = self.q_n = 0
        self.sections: list[tuple[str, str]] = []
        self.labels: dict[str, tuple[str, str]] = {}
        self.widgets: set[str] = set()
        self.errors: list[str] = []
        self.stats = {"fig": 0, "wave": 0, "sch": 0, "run": 0, "code": 0, "lab": 0, "quiz": 0, "ex": 0, "widget": 0}
        self.in_lab = False

    def num(self, n: int) -> str:
        return f"{self.no}-{n}" if self.no else str(n)

    def error(self, msg: str) -> str:
        self.errors.append(msg)
        return f'<div class="box warn"><div class="hd"><span class="tag">构建错误</span></div><pre>{escape(msg)}</pre></div>'

    def path(self, p: str) -> Path:
        return (ROOT / self.cwd / p[2:]) if p.startswith("./") else (ROOT / p)


# ─────────────────────────────── inline ───────────────────────────────
def inline(s: str, pg: Page) -> str:
    # code spans are lifted out first, so `**` around a code span still pairs up
    codes: list[str] = []

    def lift(m: re.Match) -> str:
        body = m.group(2).strip() if len(m.group(1)) > 1 else m.group(2)   # `` `x` `` holds a backtick
        codes.append(f"<code>{escape(body)}</code>")
        return f"\x02{len(codes) - 1}\x02"

    s = re.sub(r"(`+)(.+?)\1", lift, s)
    s = _inline_text(s, pg)
    return re.sub(r"\x02(\d+)\x02", lambda m: codes[int(m.group(1))], s)


def _inline_text(s: str, pg: Page) -> str:
    s = escape(s, quote=False)
    s = re.sub(rf"&lt;(/?(?:{SAFE_TAGS})(?:\s[^&]*?)?)&gt;", r"<\1>", s)
    s = re.sub(r"\[\[(c\d\d|a\d|index)(#[\w-]+)?(?:\|([^\]]+))?\]\]", lambda m: pg.book.xref(pg, m.group(1), m.group(2) or "", m.group(3)), s)
    s = re.sub(r"\[\[(#[\w-]+)\|([^\]]+)\]\]", r'<a href="\1">\2</a>', s)          # [[#id|文字]]：本页的一节
    if "[[" in s:
        pg.errors.append(f"认不出的链接写法：{s[s.index('[['):][:60]}")
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    # single * for emphasis; ASCII word characters next to it mean multiplication or a glob, not markup
    s = re.sub(r"(?<![*A-Za-z0-9_])\*(?=\S)([^*]+?)(?<=\S)\*(?![*A-Za-z0-9_])", r"<em>\1</em>", s)
    s = re.sub(r"==(.+?)==", r"<mark>\1</mark>", s)
    s = re.sub(r"\{(fig|lab):([\w-]+)\}", lambda m: f"\x00{m.group(1)}:{m.group(2)}\x00", s)
    return s


def _link(m: re.Match) -> str:
    text, url = m.group(1), m.group(2)
    ext = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
    return f'<a href="{url}"{ext}>{text}</a>'


def resolve_labels(html: str, pg: Page) -> str:
    def sub(m: re.Match) -> str:
        key = m.group(1)
        if key not in pg.labels:
            pg.errors.append(f"未定义的引用 {{{key}}}")
            return f"<mark>?{key}</mark>"
        text, anchor = pg.labels[key]
        return f'<a href="#{anchor}">{text}</a>'
    return re.sub(r"\x00([\w:-]+)\x00", sub, html)


# ─────────────────────────────── code blocks ───────────────────────────────
def _balanced_lines(html: str) -> list[str]:
    """Split highlighted HTML into lines, closing / reopening spans that cross a line break."""
    lines, carry = [], ""
    for line in html.split("\n"):
        line = carry + line
        opened = re.findall(r'<span class="[^"]*">|</span>', line)
        depth, last = 0, ""
        for tag in opened:
            if tag == "</span>":
                depth -= 1
            else:
                depth += 1
                last = tag
        carry = last if depth > 0 else ""
        lines.append(line + ("</span>" if depth > 0 else ""))
    return lines


def code_block(src: str, lang: str, title: str = "", *, first: int = 1, numbers: bool = False, hl: set[int] | None = None,
               note: str = "") -> str:
    src = src.rstrip("\n")
    lines = _balanced_lines(highlight(src, lang))
    body = []
    for i, line in enumerate(lines):
        n = first + i
        ln = f'<span class="ln">{n}</span>' if numbers else ""
        body.append(f'<span class="hl">{ln}{line or " "}</span>' if hl and n in hl else ln + line)
    bar = (f'<div class="bar"><span class="file">{escape(title)}</span>' if title else '<div class="bar">')
    if note:
        bar += f'<span class="note">{escape(note)}</span>'
    bar += f'<span class="lang">{escape(lang_label(lang, lang))}</span><button type="button" class="copy">复制</button></div>'
    return f'<div class="code">{bar}<pre><code>{chr(10).join(body)}</code></pre></div>'


def term_block(cmds: list[str], out_lines: list[str] | None, *, cwd: str = "", tag: str = "", real: bool = False) -> str:
    rows = [f'<span class="cmd">{escape(c)}</span>' for c in cmds]
    if out_lines is not None:
        rows += [f'<span class="cut">{escape(line)}</span>' if line.startswith("\x01") else term_line(line) for line in out_lines]
    rows = [r.replace("\x01", "") for r in rows]
    bar = '<div class="bar"><span class="dots"><i></i><i></i><i></i></span>'
    if cwd and cwd != ".":
        bar += f'<span class="cwd">{escape(cwd)}</span>'
    bar += f'<span class="tag{" real" if real else ""}">{escape(tag)}</span><button type="button" class="copy" data-copy="{escape(chr(10).join(cmds))}">复制命令</button></div>'
    return f'<div class="term">{bar}<pre>{chr(10).join(rows)}</pre></div>'


# ─────────────────────────────── directives ───────────────────────────────
def parse_args(s: str) -> tuple[list[str], dict[str, str]]:
    pos, kw = [], {}
    for tok in shlex.split(s):
        m = re.match(r"^([A-Za-z_]\w*)=(.*)$", tok, re.S)
        if m:
            kw[m.group(1)] = m.group(2)
        else:
            pos.append(tok)
    return pos, kw


def figure(pg: Page, art: str, caption: str, *, cls: str, ident: str | None = None, src: str = "", wide: bool = False,
           zoom: bool = True) -> str:
    pg.fig_n += 1
    no = pg.num(pg.fig_n)
    anchor = f"fig-{ident or pg.fig_n}"
    if ident:
        pg.labels[f"fig:{ident}"] = (f"图 {no}", anchor)
    tag = f'<span class="src">{escape(src)}</span>' if src else ""
    klass = f"fig {cls}" + (" zoomable" if zoom else "") + (" wide" if wide else "")
    return (f'<figure class="{klass}" id="{anchor}"><div class="art">{art}</div>'
            f'<figcaption><span class="no">图 {no}</span><span>{inline(caption, pg)}</span>{tag}</figcaption></figure>')


def d_fig(pg, pos, kw, cap):
    name = pos[0]
    fn = pg.book.figs.get(name)
    if fn is None:
        return pg.error(f"@fig {name}: 没有这个图")
    art = fn()
    art = art if isinstance(art, str) else art.svg()
    pg.stats["fig"] += 1
    return figure(pg, art, cap, cls="draw", ident=name, wide="wide" in pos)


def _must(kw, out: str) -> str | None:
    """`must="re1;;re2"`: every pattern has to occur in the command output.  Ties numbers quoted in
    the prose (a failure time, a step count) to the run, so a silent drift becomes a build error."""
    for pat in kw.get("must", "").split(";;"):
        if pat and not re.search(pat, out):
            return pat
    return None


def d_wave(pg, pos, kw, cap):
    path = pg.path(kw["vcd"])
    if "run" in kw:
        # the dump is snapshotted with the cached run: a later command that rewrites the same
        # file (a deliberately broken design, say) cannot leak into this figure
        cwd = kw.get("cwd", pg.cwd)
        rel = str(path.relative_to(ROOT / cwd))
        res = runner.run(kw["run"], cwd, save=[rel])
        if res.rc and kw.get("expect") != "any":
            return pg.error(f"@wave: `{kw['run']}` 返回 {res.rc}\n{res.out[-1200:]}")
        missing = _must(kw, res.out)
        if missing:
            return pg.error(f"@wave `{kw['run']}`：输出里没有 must= 要求的 {missing!r}\n{res.out[-1200:]}")
        path = res.files.get(rel, path)
    if not path.exists():
        return pg.error(f"@wave: 找不到 {path.relative_to(ROOT)}（先用 run= 生成）")
    marks = [(float(a), b) for a, _, b in (m.partition(":") for m in kw.get("marks", "").split(";") if m)]
    bands = []
    for item in kw.get("bands", "").split(";"):
        if item:
            span, _, txt = item.partition(":")
            a, b = span.split("-")
            bands.append((float(a), float(b), txt))
    try:
        svg = wave.render(wave.Vcd(path), kw["rows"], float(kw.get("t0", 0)), float(kw["t1"]), unit=kw.get("unit", "ns"),
                          width=int(kw.get("w", 820)), marks=marks, bands=bands, edges=kw.get("edges"),
                          cycles="cycles" in pos or "cyc" in kw, tick=float(kw["tick"]) if "tick" in kw else None,
                          cyc_label=kw.get("cyc", "周期"), axis="noaxis" not in pos)
    except KeyError as exc:
        return pg.error(f"@wave: {exc}")
    pg.stats["wave"] += 1
    return figure(pg, svg, cap, cls="wave", ident=kw.get("id"), src=kw.get("tool", "实测波形 · " + Path(kw["vcd"]).name), wide="wide" in pos)


def d_sch(pg, pos, kw, cap):
    files = [str(pg.path(f).relative_to(ROOT)) for f in kw["src"].split(",")]
    try:
        svg, shown = sch.schematic(files, kw["top"], kw.get("mode", "rtl"), kw.get("script"), float(kw.get("scale", 1)))
    except (RuntimeError, KeyError) as exc:
        return pg.error(f"@sch {kw.get('top')}: {exc}")
    pg.stats["sch"] += 1
    return figure(pg, svg, cap, cls="sch", ident=kw.get("id"), src="Yosys + netlistsvg", wide="wide" in pos)


def d_code(pg, pos, kw, cap):
    path = pg.path(kw.get("file") or pos[0])
    if not path.exists():
        return pg.error(f"@code: 找不到 {path}")
    lines = path.read_text(encoding="utf-8").rstrip("\n").split("\n")
    a, b = 0, len(lines)
    if "from" in kw:
        hits = [i for i, t in enumerate(lines) if re.search(kw["from"], t)]
        if not hits:
            return pg.error(f"@code {path.name}: from={kw['from']!r} 没有匹配")
        a = hits[int(kw.get("nth", 1)) - 1]
    if "to" in kw:
        hits = [i for i, t in enumerate(lines) if i >= a and re.search(kw["to"], t)]     # may be the `from` line itself
        if not hits:
            return pg.error(f"@code {path.name}: to={kw['to']!r} 没有匹配")
        b = hits[0] + 1
    if "upto" in kw:       # like to=, but the matching line itself is left out (and so are blank lines before it)
        hits = [i for i, t in enumerate(lines) if i > a and re.search(kw["upto"], t)]
        if not hits:
            return pg.error(f"@code {path.name}: upto={kw['upto']!r} 没有匹配")
        b = hits[0]
        while b > a + 1 and not lines[b - 1].strip():
            b -= 1
    if "lines" in kw:
        x, _, y = kw["lines"].partition("-")
        a, b = int(x) - 1, int(y or x)
    part = lines[a:b]
    indent = min((len(t) - len(t.lstrip()) for t in part if t.strip()), default=0)
    part = [t[indent:] for t in part]
    lang = kw.get("lang") or SUFFIX_LANG.get(path.suffix, "make" if path.name == "Makefile" else "text")
    hl = None
    if "hl" in kw:
        hl = {a + 1 + i for i, t in enumerate(part) if re.search(kw["hl"], t)}
    rel = str(path.relative_to(ROOT))
    whole = a == 0 and b == len(lines)
    note = "" if whole else f"第 {a + 1} 行" if b == a + 1 else f"第 {a + 1}–{b} 行"
    pg.stats["code"] += 1
    return code_block("\n".join(part), lang, kw.get("title", rel), first=a + 1, numbers="noln" not in pos, hl=hl, note=note)


def d_run(pg, pos, kw, cap):
    cmd = kw.get("cmd") or " ".join(pos)
    cwd = kw.get("cwd", pg.cwd)
    res = runner.run(cmd, cwd, deps=[d for d in kw.get("deps", "").split(",") if d],
                     scope=[d for d in kw["scope"].split(",") if d] if "scope" in kw else None)
    expect = kw.get("expect", "0")
    if expect != "any" and res.rc != int(expect):
        return pg.error(f"@run `{cmd}`（{cwd}）返回 {res.rc}，预期 {expect}\n{res.out[-1500:]}")
    missing = _must(kw, res.out)
    if missing:
        return pg.error(f"@run `{cmd}`：输出里没有 must= 要求的 {missing!r}\n{res.out[-1500:]}")
    pg.stats["run"] += 1
    lines = res.out.split("\n") if res.out else []
    if "strip" in kw:        # cut a pattern out of every line (time stamps, long path prefixes)
        lines = [re.sub(kw["strip"], "", t) for t in lines]
    if "drop" in kw:
        lines = [t for t in lines if not re.search(kw["drop"], t)]
    if "keep" in kw:
        # show only the matching lines; one closing note says how many others there were
        kept = [t for t in lines if re.search(kw["keep"], t)]
        if len(kept) < len(lines):
            kept.append("\x01（另有 %d 行输出未显示）" % (len(lines) - len(kept)))
        lines = kept
    head, tail = int(kw.get("head", 0)), int(kw.get("tail", 0))
    if (head or tail) and len(lines) > head + tail + 1:
        cut = len(lines) - head - tail
        lines = lines[:head] + ["\x01… 省略 %d 行 …" % cut] + (lines[-tail:] if tail else [])
    if "width" in kw:
        w = int(kw["width"])
        lines = [t if len(t) <= w or t.startswith("\x01") else t[:w - 1] + "…" for t in lines]
    shown = kw.get("show", cmd)
    if "out" in kw and kw["out"] == "0":
        lines = []
    tag = "实测输出" if lines else "已执行"
    return term_block([shown], lines, cwd=cwd, tag=tag, real=True)


def d_widget(pg, pos, kw, cap):
    name = pos[0]
    pg.widgets.add(name)
    pg.stats["widget"] += 1
    data = escape(json.dumps(kw, ensure_ascii=False))
    hd = f'<div class="hd"><span class="tag">动手试</span>{inline(cap, pg)}</div>' if cap else ""
    return f'<div class="widget" data-w="{name}" data-args="{data}">{hd}<div class="w-body"></div></div>'


def d_gen(pg, pos, kw, cap):
    fn = pg.book.gens.get(pos[0])
    if fn is None:
        return pg.error(f"@gen {pos[0]}: 没有这个生成器")
    return fn(pg, pos[1:], kw, cap)


DIRECTIVES = {"fig": d_fig, "wave": d_wave, "sch": d_sch, "code": d_code, "run": d_run, "widget": d_widget, "gen": d_gen}


# ─────────────────────────────── containers ───────────────────────────────
def c_box(kind):
    def make(pg, arg, body):
        title = inline(arg, pg) if arg else ""
        return f'<div class="box {kind}"><div class="hd"><span class="tag">{BOX_TAGS[kind]}</span>{title}</div>{blocks(body, pg)}</div>'
    return make


def c_deep(pg, arg, body):
    return (f'<details class="fold"><summary><span class="tag">深入</span>{inline(arg, pg)}</summary>'
            f'<div class="in">{blocks(body, pg)}</div></details>')


def c_fold(pg, arg, body):
    return f'<details class="fold"><summary>{inline(arg, pg)}</summary><div class="in">{blocks(body, pg)}</div></details>'


def _split(body: list[str], sep: str) -> list[list[str]]:
    parts, cur = [], []
    for line in body:
        if line.strip() == sep:
            parts.append(cur)
            cur = []
        else:
            cur.append(line)
    parts.append(cur)
    return parts


def c_predict(pg, arg, body):
    parts = _split(body, "---")
    ask = blocks(parts[0], pg)
    ans = blocks(parts[1], pg) if len(parts) > 1 else ""
    return (f'<div class="predict"><div class="hd"><span class="tag">先猜后看</span>{inline(arg, pg)}</div>{ask}'
            f'<details><summary>想好了，看答案</summary><div class="ans">{ans}</div></details></div>')


def c_lab(pg, arg, body):
    pg.lab_n += 1
    pg.stats["lab"] += 1
    saved = pg.cwd
    m = re.match(r"^(\S+)\s+(.*)$", arg)
    title = arg
    if m and ("/" in m.group(1) or (m.group(1).isascii() and (ROOT / m.group(1)).is_dir())):     # labs/c08_verify, cpu, soc …
        pg.cwd, title = m.group(1), m.group(2)
    no = f"{pg.no}.{pg.lab_n}" if pg.no else str(pg.lab_n)
    pg.in_lab = True
    inner = blocks(body, pg)
    pg.in_lab = False
    out = (f'<section class="lab" id="lab-{pg.lab_n}"><div class="hd"><span class="no">实验 {no}</span><h3>{inline(title, pg)}</h3>'
           f'<span class="dir">{escape(pg.cwd)}/</span></div><div class="in">{inner}</div></section>')
    pg.cwd = saved
    return out


def c_key(pg, arg, body):
    return f'<section class="key"><div class="hd">{inline(arg or "本章要点", pg)}</div>{blocks(body, pg)}</section>'


def c_quiz(pg, arg, body):
    items, cur = [], None
    for line in body:
        t = line.strip()
        if t.startswith("? "):
            cur = {"q": t[2:], "opts": [], "why": ""}
            items.append(cur)
        elif t[:2] in ("- ", "+ ") and cur is not None:
            cur["opts"].append((t[2:], t[0] == "+"))
        elif t.startswith("! ") and cur is not None:
            cur["why"] = t[2:]
        elif t and cur is not None and cur["why"]:
            cur["why"] += t
    out = []
    for it in items:
        pg.q_n += 1
        pg.stats["quiz"] += 1
        opts = "".join(f'<label><input type="radio" name="q{pg.q_n}" value="{int(ok)}"><span>{inline(text, pg)}</span></label>'
                       for text, ok in it["opts"])
        if sum(ok for _, ok in it["opts"]) != 1:
            pg.errors.append(f"自测题需要恰好一个正确选项：{it['q']}")
        out.append(f'<div class="q"><p class="qt">{pg.q_n}. {inline(it["q"], pg)}</p>{opts}<div class="why"><b>解析</b>　{inline(it["why"], pg)}</div></div>')
    return f'<section class="quiz"><div class="hd">{inline(arg or "自测", pg)}<small>选一个答案，立即看解析</small></div>{"".join(out)}</section>'


def c_ex(pg, arg, body):
    pg.ex_n += 1
    pg.stats["ex"] += 1
    parts = _split(body, "---")
    sol = (f'<details><summary>参考答案</summary>{blocks(parts[1], pg)}</details>' if len(parts) > 1 else "")
    no = f"{pg.no}.{pg.ex_n}" if pg.no else str(pg.ex_n)
    return f'<div class="ex"><div class="hd"><span class="tag">练习 {no}</span>{inline(arg, pg)}</div>{blocks(parts[0], pg)}{sol}</div>'


def c_cols(pg, arg, body):
    parts = _split(body, "+++")
    style, cls = "", "cols"
    for tok in arg.split():
        if tok == "mid":
            cls += " mid"
        elif ":" in tok:
            style = ' style="grid-template-columns:' + " ".join(f"minmax(0,{x}fr)" for x in tok.split(":")) + '"'
    cols = "".join(f'<div class="col">{blocks(p, pg)}</div>' for p in parts)
    style = style or f' style="--n:{len(parts)}"'
    return f'<div class="{cls}"{style}>{cols}</div>'


def c_vs(pg, arg, body):
    """Two cards side by side.  `::: vs bad` colours them wrong / right; plain `::: vs` is neutral."""
    parts = _split(body, "+++")
    cls = "vs bad" if arg.strip() == "bad" else "vs"
    return f'<div class="{cls}">' + "".join(f'<div class="col">{blocks(p, pg)}</div>' for p in parts) + "</div>"


def c_wide(pg, arg, body):
    return f'<div class="wide">{blocks(body, pg)}</div>'


def c_html(pg, arg, body):
    return "\n".join(body)


CONTAINERS = {**{k: c_box(k) for k in BOX_TAGS}, "deep": c_deep, "fold": c_fold, "predict": c_predict, "lab": c_lab, "key": c_key,
              "quiz": c_quiz, "ex": c_ex, "cols": c_cols, "vs": c_vs, "wide": c_wide, "html": c_html}

# ─────────────────────────────── blocks ───────────────────────────────
LIST_RE = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")
START_RE = re.compile(r"^(```|:::|@[a-z]+\b|#{1,3}\s|\||>\s|---\s*$|\s*(?:[-*]|\d+\.)\s)")


def join_lines(lines: list[str]) -> str:
    out = lines[0].strip()
    for nxt in lines[1:]:
        nxt = nxt.strip()
        if out and nxt and re.match(rf"[{CJK}]", out[-1]) and re.match(rf"[{CJK}]", nxt[0]):
            out += nxt
        else:
            out += " " + nxt
    return out


def blocks(lines: list[str], pg: Page) -> str:
    out: list[str] = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        # fenced code
        if line.startswith("```"):
            info = line[3:].strip()
            j = i + 1
            while j < n and not lines[j].startswith("```"):
                j += 1
            src = "\n".join(lines[i + 1:j])
            lang, _, title = info.partition(" ")
            lang = lang or "text"
            if lang_of(lang) == "sh":
                cmds = [t for t in src.split("\n")]
                out.append(term_block(cmds, None, tag=title.strip() or "命令"))
            elif lang == "out":
                out.append(term_block([], src.split("\n"), tag=title.strip() or "输出"))
            else:
                out.append(code_block(src, lang, title.strip()))
            i = j + 1
            continue
        # container
        m = re.match(r"^(:{3,})\s*([a-z]+)\s*(.*)$", line)
        if m:
            fence, kind, arg = m.group(1), m.group(2), m.group(3).strip()
            depth, j = 1, i + 1
            while j < n:
                t = lines[j]
                # nested containers may be indented (inside a list item)
                if re.match(rf"^\s*{fence}\s*[a-z]+", t) and not t.lstrip().startswith(fence + ":"):
                    depth += 1
                elif t.strip() == fence:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            body = lines[i + 1:j]
            fn = CONTAINERS.get(kind)
            out.append(fn(pg, arg, body) if fn else pg.error(f"未知容器 ::: {kind}"))
            i = j + 1
            continue
        # directive
        m = re.match(r"^@([a-z]+)\b\s*(.*)$", line)
        if m and m.group(1) in DIRECTIVES:
            rest = m.group(2)
            while rest.endswith("\\") and i + 1 < n:      # line continuation
                i += 1
                rest = rest[:-1] + " " + lines[i].strip()
            args, _, cap = rest.partition(" :: ")
            try:
                pos, kw = parse_args(args)
                out.append(DIRECTIVES[m.group(1)](pg, pos, kw, cap.strip()))
            except Exception as exc:  # noqa: BLE001 - shown on the page and in the build log
                out.append(pg.error(f"@{m.group(1)} {args}\n{type(exc).__name__}: {exc}"))
            i += 1
            continue
        # heading
        m = re.match(r"^(#{1,3})\s+(.*?)(?:\s*\{#([\w-]+)\})?\s*$", line)
        if m:
            level, title, ident = len(m.group(1)), m.group(2), m.group(3)
            if level == 1:
                pg.sec_n += 1
                pg.sub_n = 0
                ident = ident or f"s{pg.sec_n}"
                pg.sections.append((ident, re.sub(r"[`*=]", "", title)))
                sn = f"{pg.no}.{pg.sec_n}" if pg.no else f"{pg.sec_n:02d}"
                out.append(f'<h2 id="{ident}"><span class="sn">{sn}</span><span>{inline(title, pg)}</span></h2>')
            else:
                pg.sub_n += 1
                ident = ident or f"s{pg.sec_n}-{pg.sub_n}"
                tag = "h3" if level == 2 else "h4"
                out.append(f'<{tag} id="{ident}">{inline(title, pg)}</{tag}>')
            i += 1
            continue
        # table
        if line.startswith("|"):
            j = i
            while j < n and lines[j].startswith("|"):
                j += 1
            out.append(table(lines[i:j], pg))
            i = j
            continue
        # list
        m = LIST_RE.match(line)
        if m and not m.group(1):
            j = i
            while j < n:
                t = lines[j]
                if LIST_RE.match(t) and not LIST_RE.match(t).group(1):
                    j += 1
                elif t.startswith("  ") and t.strip():
                    j += 1
                elif not t.strip() and j + 1 < n and (lines[j + 1].startswith("  ") or (LIST_RE.match(lines[j + 1]) and not LIST_RE.match(lines[j + 1]).group(1))):
                    j += 1
                else:
                    break
            out.append(listing(lines[i:j], pg))
            i = j
            continue
        if line.startswith("> "):
            j = i
            while j < n and lines[j].startswith(">"):
                j += 1
            out.append("<blockquote>" + blocks([t[1:].lstrip() for t in lines[i:j]], pg) + "</blockquote>")
            i = j
            continue
        if line.strip() == "---":
            out.append("<hr>")
            i += 1
            continue
        # paragraph
        j = i + 1
        while j < n and lines[j].strip() and not START_RE.match(lines[j]):
            j += 1
        if re.match(r"\s*@(run|wave|code|fig|gen|sch|widget)\b", line) or re.match(r"\s*\d+\.\s*$", line):
            # a directive or an empty list item that fell through to plain text: never let that reach a page silently
            pg.error(f"这一行没有被识别成指令 / 列表项，而是当成了正文：{line.strip()[:80]}")
        out.append(f"<p>{inline(join_lines(lines[i:j]), pg)}</p>")
        i = j
    return "\n".join(out)


def listing(lines: list[str], pg: Page) -> str:
    ordered = bool(re.match(r"\d+\.", LIST_RE.match(lines[0]).group(2)))
    items: list[list[str]] = []
    for t in lines:
        m = LIST_RE.match(t)
        if m and not m.group(1):
            items.append([m.group(3)])
        else:
            items[-1].append(t)
    html = []
    for it in items:
        rest = textwrap.dedent("\n".join(it[1:])).split("\n") if len(it) > 1 else []
        # continuation lines directly after the first one belong to the same paragraph
        first = [it[0]]
        while rest and rest[0].strip() and not START_RE.match(rest[0]):
            first.append(rest.pop(0))
        body = inline(join_lines(first), pg)
        if any(t.strip() for t in rest):
            body = f"<p>{body}</p>" + blocks(rest, pg)
        html.append(f"<li>{body}</li>")
    tag = "ol" if ordered else "ul"
    cls = ' class="steps"' if ordered and pg.in_lab else ""
    return f"<{tag}{cls}>{''.join(html)}</{tag}>"


def _cells(line: str) -> list[str]:
    """Split one table row on `|`, except an escaped `\\|` and a `|` inside a [[link|text]]."""
    out, cur, depth, k = [], "", 0, 0
    while k < len(line):
        two = line[k:k + 2]
        if two in ("[[", "]]"):
            depth += 1 if two == "[[" else -1
            cur += two
            k += 2
            continue
        if two == "\\|":
            cur += two
            k += 2
            continue
        if line[k] == "|" and depth <= 0:
            out.append(cur)
            cur = ""
        else:
            cur += line[k]
        k += 1
    out.append(cur)
    return [c.strip() for c in out]


def table(lines: list[str], pg: Page) -> str:
    rows = [_cells(t.strip().strip("|")) for t in lines]
    align = [""] * len(rows[0])
    body = rows[1:]
    if len(rows) > 1 and all(re.fullmatch(r":?-{2,}:?", c) for c in rows[1]):
        for k, c in enumerate(rows[1]):
            align[k] = "c" if c.startswith(":") and c.endswith(":") else "r" if c.endswith(":") else ""
        body = rows[2:]

    def cell(tag: str, k: int, text: str) -> str:
        cls = align[k] if k < len(align) else ""
        raw = text.replace("\\|", "|")
        if raw in ("✓", "✗"):
            cls = (cls + " " + ("yes" if raw == "✓" else "no")).strip()
        return f'<{tag}{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{inline(raw, pg)}</{tag}>'

    head = "<tr>" + "".join(cell("th", k, c) for k, c in enumerate(rows[0])) + "</tr>"
    trs = "".join("<tr>" + "".join(cell("td", k, c) for k, c in enumerate(r)) + "</tr>" for r in body)
    return f'<div class="tbl"><table><thead>{head}</thead><tbody>{trs}</tbody></table></div>'


def render(text: str, pg: Page) -> str:
    html = blocks(text.replace("\t", "    ").split("\n"), pg)
    return resolve_labels(html, pg)
