"""书稿标记 → HTML。写法说明见 src/WRITING.txt 的“书稿标记”一节，这里只列名字：

块：    # ## ###  段落  列表  表格  > 引言  ``` 代码  ---
指令：  @fig @scene @wave @sch @code @file @run @img @tree @widget @gen
容器：  ::: note tip warn tool hist rule real ask deep fold predict lab key check quiz ex pits terms cards cols vs wide html
行内：  `代码` **粗** *强调* ==高亮== [文字](url) [[章]] [[章#节|文字]] [[#节|文字]] {fig:名} {lab:名} {ex:名} {t:术语|文字}
"""
from __future__ import annotations

import json
import re
import shlex
import shutil
import sys
import textwrap
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runner  # noqa: E402
import scene  # noqa: E402
import sch  # noqa: E402
import wave  # noqa: E402
from env import ROOT  # noqa: E402
from hilite import highlight, lang_label, lang_of, term_line  # noqa: E402

CJK = r"⺀-鿿＀-￯　-〿“”‘’…—"
SUFFIX_LANG = {".sv": "sv", ".svh": "sv", ".v": "v", ".vh": "v", ".s": "asm", ".S": "asm", ".c": "c", ".h": "c", ".cpp": "cpp", ".hpp": "cpp",
               ".py": "py", ".mk": "make", ".ys": "ys", ".sby": "sby", ".eqy": "sby", ".json": "json", ".ld": "ld", ".pcf": "pcf", ".lpf": "pcf",
               ".cst": "pcf", ".hex": "text", ".txt": "text", ".tcl": "tcl", ".sdc": "tcl", ".gtkw": "text", ".cfg": "tcl", ".sp": "spice",
               ".spice": "spice", ".lib": "lib", ".lef": "lef", ".def": "lef", ".dts": "dts", ".yaml": "yaml", ".yml": "yaml"}
BOX = {"note": "概念", "tip": "技巧", "warn": "陷阱", "tool": "工具", "hist": "小知识", "rule": "规则", "real": "真实项目里", "ask": "你可能会问"}
SAFE_TAGS = r"sub|sup|br|kbd|b|i|u|small|wbr|span|abbr|s"
SLUG = r"[a-z][a-z0-9_]*"


class Page:
    """渲染一页的过程中积累的东西。"""

    def __init__(self, book, ch: dict):
        self.book, self.ch = book, ch
        self.cwd = ch.get("dir", ".")
        self.no = ch.get("no", "")            # "11"、"A3"、"P2"（项目）或 ""
        self.fig_n = self.lab_n = self.ex_n = self.q_n = self.sec_n = self.sub_n = 0
        self.labels: dict[str, tuple[str, str]] = {}
        self.sections: list[tuple[str, str, int]] = []
        self.widgets: set[str] = set()
        self.errors: list[str] = []
        self.warns: list[str] = []
        self.in_lab = False
        self.stats = {k: 0 for k in ("fig", "wave", "sch", "code", "run", "widget", "lab", "ex", "quiz", "img", "card")}

    def num(self, n: int) -> str:
        return f"{self.no}-{n}" if self.no else str(n)

    def error(self, msg: str) -> str:
        self.errors.append(msg)
        return f'<pre class="builderr">{escape(msg)}</pre>'

    def path(self, p: str) -> Path:
        """./x 或 ../x 相对当前实验目录，其余相对课程根目录。"""
        return (ROOT / self.cwd / p).resolve() if p.startswith(("./", "../")) else (ROOT / p)


# ─────────────────────────────── 行内 ───────────────────────────────
def inline(s: str, pg: Page) -> str:
    codes: list[str] = []

    def keep(m: re.Match) -> str:
        c = m.group(2)
        if len(m.group(1)) > 1 and c[0] == c[-1] == " " and c.strip():       # `` `a` ``：贴着反引号的那个空格不算内容
            c = c[1:-1]
        codes.append(f"<code>{escape(c)}</code>")
        return f"\x02{len(codes) - 1}\x02"
    s = re.sub(r"(`+)(.+?)\1", keep, s)
    s = _inline_text(s, pg)
    return re.sub(r"\x02(\d+)\x02", lambda m: codes[int(m.group(1))], s)


def _inline_text(s: str, pg: Page) -> str:
    s = escape(s, quote=False)
    s = re.sub(rf"&lt;(/?(?:{SAFE_TAGS})(?:\s[^&]*?)?)&gt;", r"<\1>", s)
    s = re.sub(rf"\[\[({SLUG})(#[\w-]+)?(?:\|([^\]]+))?\]\]", lambda m: pg.book.xref(pg, m.group(1), m.group(2) or "", m.group(3)), s)
    s = re.sub(r"\[\[(#[\w-]+)\|([^\]]+)\]\]", _here(pg), s)
    if "[[" in s:
        pg.errors.append(f"认不出的链接写法：{s[s.index('[['):][:60]}")
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, s)
    s = re.sub(r"\{t:([\w-]+)(?:\|([^}]+))?\}", lambda m: pg.book.term(pg, m.group(1), m.group(2)), s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    # 单个 * 是强调；两边挨着 ASCII 字母数字的是乘号或通配符，不动
    s = re.sub(r"(?<![*A-Za-z0-9_])\*(?=\S)([^*]+?)(?<=\S)\*(?![*A-Za-z0-9_])", r"<em>\1</em>", s)
    s = re.sub(r"==(.+?)==", r"<mark>\1</mark>", s)
    return re.sub(r"\{(fig|lab|ex):([\w-]+)\}", lambda m: f"\x00{m.group(1)}:{m.group(2)}\x00", s)


def _here(pg: Page):
    def sub(m: re.Match) -> str:
        pg.book.local_refs.append((pg.ch["id"], m.group(1)[1:]))
        return f'<a href="{m.group(1)}">{m.group(2)}</a>'
    return sub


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


def plain(s: str) -> str:
    """行内标记去掉之后的纯文字（目录、搜索、提示框用）。"""
    s = re.sub(rf"\[\[{SLUG}(?:#[\w-]+)?\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[#[\w-]+\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", s)
    s = re.sub(r"\{t:([\w-]+)\|([^}]+)\}", r"\2", s)
    s = re.sub(r"\{t:([\w-]+)\}", r"\1", s)
    s = re.sub(r"</?[a-z]+[^>]*>", "", s)
    return re.sub(r"[`*]|==", "", s).strip()


# ─────────────────────────────── 代码与终端 ───────────────────────────────
def _balanced_lines(html: str) -> list[str]:
    """按行切开高亮后的 HTML，跨行的 span 在行尾关上、下一行重新打开。"""
    lines, carry = [], ""
    for line in html.split("\n"):
        line = carry + line
        depth, last = 0, ""
        for tag in re.findall(r'<span class="[^"]*">|</span>', line):
            if tag == "</span>":
                depth -= 1
            else:
                depth += 1
                last = tag
        carry = last if depth > 0 else ""
        lines.append(line + ("</span>" if depth > 0 else ""))
    return lines


def code_block(src: str, lang: str, title: str = "", *, first: int = 1, numbers: bool = False, hl: set[int] | None = None,
               note: str = "", href: str = "", marks: dict[int, str] | None = None, cap: str = "") -> str:
    src = src.rstrip("\n")
    lines = _balanced_lines(highlight(src, lang))
    body = []
    for i, line in enumerate(lines):
        n = first + i
        ln = f'<span class="ln">{n}</span>' if numbers else ""
        mk = f'<span class="cm">{marks[n]}</span>' if marks and n in marks else ""
        text = (line or " ") + mk
        body.append(f'<span class="hl">{ln}{text}</span>' if hl and n in hl else ln + text)
    name = (f'<a class="file" href="{escape(href)}">{escape(title)}</a>' if href else f'<span class="file">{escape(title)}</span>') if title else ""
    bar = f'<div class="bar">{name}' + (f'<span class="note">{escape(note)}</span>' if note else "")
    bar += f'<span class="lang">{escape(lang_label(lang, lang))}</span><button type="button" class="copy">复制</button></div>'
    foot = f'<div class="codecap">{cap}</div>' if cap else ""
    return f'<div class="code">{bar}<pre><code>{chr(10).join(body)}</code></pre>{foot}</div>'


def term_block(cmds: list[str], out_lines: list[str] | None, *, cwd: str = "", tag: str = "", real: bool = False) -> str:
    rows = [f'<span class="l cmd">{escape(c)}</span>' if not c.startswith("#") else f'<span class="l cut">{escape(c)}</span>' for c in cmds]
    for line in out_lines or []:
        if line.startswith("\x01"):
            rows.append(f'<span class="l cut">{escape(line[1:])}</span>')
        else:
            rows.append(f'<span class="l">{term_line(line) or " "}</span>')
    bar = '<div class="bar"><span class="dots"><i></i><i></i><i></i></span>'
    if cwd and cwd != ".":
        bar += f'<span class="cwd">{escape(cwd)}</span>'
    bar += f'<span class="tag{" real" if real else ""}">{escape(tag)}</span>'
    if cmds:
        bar += f'<button type="button" class="copy" data-copy="{escape(chr(10).join(c for c in cmds if not c.startswith("#")))}">复制命令</button>'
    return f'<div class="term">{bar}</div><pre>{"".join(rows)}</pre></div>'


# ─────────────────────────────── 指令 ───────────────────────────────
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
           zoom: bool = True, data: str = "") -> str:
    pg.fig_n += 1
    no = pg.num(pg.fig_n)
    anchor = f"fig-{ident or pg.fig_n}"
    if ident:
        pg.labels[f"fig:{ident}"] = (f"图 {no}", anchor)
    if not caption:
        pg.errors.append(f"图 {no}（{ident or cls}）没有图注")
    tag = f'<span class="src">{escape(src)}</span>' if src else ""
    klass = f"fig {cls}" + (" zoomable" if zoom else "") + (" wide" if wide else "")
    return (f'<figure class="{klass}" id="{anchor}"{data}><div class="art">{art}</div>'
            f'<figcaption><span class="no">图 {no}</span><span>{inline(caption, pg)}</span>{tag}</figcaption></figure>')


def d_fig(pg, pos, kw, cap):
    name = pos[0]
    fn = pg.book.figs.get(name)
    if fn is None:
        return pg.error(f"@fig {name}：没有这个图（src/figs 里用 @fig(\"{name}\") 登记）")
    art = fn()
    if not isinstance(art, str):
        for w in art.lint():
            pg.warns.append(f"图 {name}：{w}")
        art = art.svg()
    pg.stats["fig"] += 1
    return figure(pg, art, cap, cls="draw", ident=name, wide="wide" in pos)


def d_scene(pg, pos, kw, cap):
    """三维图：@scene 名字 [w=宽] :: 图注。图是 tools/blend/render.py 事先渲染好的。"""
    name = pos[0]
    info = scene.load(name)
    if info is None:
        return pg.error(f"@scene {name}：没有渲染过，运行 python3 tools/blend/render.py {name}")
    art, msgs = scene.art(name, info, float(kw["w"]) if "w" in kw else None, "book/img/" if pg.ch["id"] == "index" else "img/")
    pg.warns += [f"三维图 {name}：{m}" for m in msgs]
    pg.widgets.add("scene3d")
    pg.stats["fig"] += 1
    return figure(pg, art, cap, cls="scene", ident=kw.get("id", name), src="Blender 渲染" + (" · 可以转动" if info.get("model") else ""), wide="wide" in pos, zoom=False)


def _must(kw, out: str) -> str | None:
    """must="正则1;;正则2"：每一条都要在输出里出现。正文里引用的数字就是这样和实际运行绑在一起的。"""
    for pat in kw.get("must", "").split(";;"):
        if pat and not re.search(pat, out, re.M):
            return pat
    return None


def d_wave(pg, pos, kw, cap):
    path = pg.path(kw["vcd"])
    if "run" in kw:
        cwd = kw.get("cwd", pg.cwd)
        rel = str(path.relative_to((ROOT / cwd).resolve()))
        res = runner.run(kw["run"], cwd, save=[rel], deps=[d for d in kw.get("deps", "").split(",") if d],
                         scope=[d for d in kw["scope"].split(",") if d] if "scope" in kw else None)
        expect = kw.get("expect", "0")               # 和 @run 一样：expect=2 表示应当返回 2，expect=any 不检查
        if expect != "any" and res.rc != int(expect):
            return pg.error(f"@wave：`{kw['run']}` 返回 {res.rc}，应当是 {expect}\n{res.out[-1200:]}")
        missing = _must(kw, res.out)
        if missing:
            res.forget()
            return pg.error(f"@wave `{kw['run']}`：输出里没有 must= 要求的 {missing!r}\n{res.out[-1200:]}")
        path = res.files.get(rel, path)
    if not path.exists():
        return pg.error(f"@wave：找不到 {path.relative_to(ROOT)}（先用 run= 生成）")
    marks = [(float(a), b) for a, _, b in (m.partition(":") for m in kw.get("marks", "").split(";") if m)]
    bands = []
    for item in kw.get("bands", "").split(";"):
        if item:
            span, _, txt = item.partition(":")
            a, b = span.split("-")
            bands.append((float(a), float(b), txt))
    try:
        svg, data = wave.render(wave.Vcd(path), kw["rows"], float(kw.get("t0", 0)), float(kw["t1"]), unit=kw.get("unit", "ns"),
                                width=int(kw.get("w", 840)), marks=marks, bands=bands, edges=kw.get("edges"),
                                cycles="cycles" in pos or "cyc" in kw, tick=float(kw["tick"]) if "tick" in kw else None,
                                cyc_label=kw.get("cyc", "周期"), axis="noaxis" not in pos)
    except KeyError as exc:
        return pg.error(f"@wave：{exc}")
    pg.stats["wave"] += 1
    return figure(pg, svg, cap, cls="wave", ident=kw.get("id"), src=kw.get("tool", "实测波形 · " + Path(kw["vcd"]).name), wide="wide" in pos,
                  zoom=False, data=f' data-wave="{escape(json.dumps(data, ensure_ascii=False, separators=(",", ":")))}"')


def d_sch(pg, pos, kw, cap):
    files = [str(pg.path(f).relative_to(ROOT)) for f in kw["src"].split(",")]
    try:
        svg, _ = sch.schematic(files, kw["top"], kw.get("mode", "rtl"), kw.get("script"), float(kw.get("scale", 1)))
    except (RuntimeError, KeyError) as exc:
        return pg.error(f"@sch {kw.get('top')}：{exc}")
    pg.stats["sch"] += 1
    return figure(pg, svg, cap, cls="sch", ident=kw.get("id"), src="Yosys + netlistsvg", wide="wide" in pos)


def d_img(pg, pos, kw, cap):
    path = pg.path(kw.get("file") or pos[0])
    if not path.exists():
        return pg.error(f"@img：找不到 {path}")
    out = ROOT / "book" / "img"
    out.mkdir(parents=True, exist_ok=True)
    name = f"{pg.ch['id']}-{path.name}"
    if not (out / name).exists() or (out / name).read_bytes() != path.read_bytes():
        shutil.copyfile(path, out / name)
    pg.stats["img"] += 1
    size = path.stat().st_size
    if size > 900_000:
        pg.warns.append(f"图片 {path.name} 有 {size / 1024:.0f} KB，偏大")
    style = f' style="width:{int(kw["w"])}px"' if "w" in kw else ""
    base = "book/img/" if pg.ch["id"] == "index" else "img/"
    art = f'<img src="{base}{escape(name)}" alt="{escape(plain(cap))}" loading="lazy"{style}>'
    return figure(pg, art, cap, cls="pic", ident=kw.get("id"), src=kw.get("tool", ""), wide="wide" in pos)


def _pick(pg, path: Path, kw) -> tuple[list[str], int, int, int] | str:
    lines = path.read_text(encoding="utf-8").rstrip("\n").split("\n")
    a, b = 0, len(lines)
    if "from" in kw:
        hits = [i for i, t in enumerate(lines) if re.search(kw["from"], t)]
        if not hits:
            return f"@code {path.name}：from={kw['from']!r} 没有匹配"
        a = hits[int(kw.get("nth", 1)) - 1]
    if "to" in kw:
        hits = [i for i, t in enumerate(lines) if i >= a and re.search(kw["to"], t)]
        if not hits:
            return f"@code {path.name}：to={kw['to']!r} 没有匹配"
        b = hits[0] + 1
    if "upto" in kw:                       # 和 to= 一样，但不含匹配到的那一行（和它前面的空行）
        hits = [i for i, t in enumerate(lines) if i > a and re.search(kw["upto"], t)]
        if not hits:
            return f"@code {path.name}：upto={kw['upto']!r} 没有匹配"
        b = hits[0]
        while b > a + 1 and not lines[b - 1].strip():
            b -= 1
    if "lines" in kw:
        x, _, y = kw["lines"].partition("-")
        a, b = int(x) - 1, int(y or x)
    part = lines[a:b]
    indent = min((len(t) - len(t.lstrip()) for t in part if t.strip()), default=0)
    return [t[indent:] for t in part], a, b, len(lines)


def _href(pg, path: Path) -> str:
    rel = str(path.relative_to(ROOT))
    return rel if pg.ch["id"] == "index" else "../" + rel


def d_code(pg, pos, kw, cap):
    path = pg.path(kw.get("file") or pos[0])
    if not path.exists():
        return pg.error(f"@code：找不到 {path}")
    got = _pick(pg, path, kw)
    if isinstance(got, str):
        return pg.error(got)
    part, a, b, total = got
    lang = kw.get("lang") or SUFFIX_LANG.get(path.suffix, "make" if path.name == "Makefile" else "text")
    hl = {a + 1 + i for i, t in enumerate(part) if re.search(kw["hl"], t)} if "hl" in kw else None
    marks = {}
    for item in kw.get("marks", "").split(";;"):
        if item:
            pat, _, sign = item.rpartition("=>")
            hits = [a + 1 + i for i, t in enumerate(part) if re.search(pat.strip(), t)]
            if not hits:
                return pg.error(f"@code {path.name}：marks 里的 {pat!r} 没有匹配")
            marks[hits[0]] = marks.get(hits[0], "") + sign.strip()
    rel = str(path.relative_to(ROOT))
    note = "" if a == 0 and b == total else f"第 {a + 1} 行" if b == a + 1 else f"第 {a + 1}–{b} 行"
    pg.stats["code"] += 1
    too = max((len(t) for t in part), default=0)
    if too > 118:
        pg.warns.append(f"{rel} 里有 {too} 个字符宽的一行，页面上要横向滚动")
    return code_block("\n".join(part), lang, kw.get("title", rel), first=a + 1, numbers="ln" in pos or (len(part) > 12 and "noln" not in pos), hl=hl,
                      note=note, href=_href(pg, path), marks=marks, cap=inline(cap, pg) if cap else "")


def d_file(pg, pos, kw, cap):
    """整份文件，默认折叠。"""
    path = pg.path(kw.get("file") or pos[0])
    if not path.exists():
        return pg.error(f"@file：找不到 {path}")
    text = path.read_text(encoding="utf-8")
    lang = kw.get("lang") or SUFFIX_LANG.get(path.suffix, "make" if path.name == "Makefile" else "text")
    rel = str(path.relative_to(ROOT))
    n = text.rstrip("\n").count("\n") + 1
    pg.stats["code"] += 1
    head = inline(cap, pg) if cap else "完整文件"
    return (f'<details class="fold filefold"><summary><span class="tag">代码</span><span>{head}</span><code>{escape(rel)}</code><small>{n} 行</small></summary>'
            f'<div class="in">{code_block(text, lang, rel, numbers=True, href=_href(pg, path))}</div></details>')


def d_run(pg, pos, kw, cap):
    cmd = kw.get("cmd") or " ".join(pos)
    cwd = kw.get("cwd", pg.cwd)
    try:
        res = runner.run(cmd, cwd, deps=[d for d in kw.get("deps", "").split(",") if d],
                         scope=[d for d in kw["scope"].split(",") if d] if "scope" in kw else None, timeout=int(kw.get("timeout", 3600)))
    except FileNotFoundError as exc:
        return pg.error(f"@run `{cmd}`：{exc}")
    expect = kw.get("expect", "0")
    bad = res.rc == 0 if expect == "fail" else expect != "any" and res.rc != int(expect)
    if bad:
        res.forget()
        return pg.error(f"@run `{cmd}`（{cwd}）返回 {res.rc}，预期 {expect}\n{res.out[-1500:]}")
    missing = _must(kw, res.out)
    if missing:
        res.forget()
        return pg.error(f"@run `{cmd}`（{cwd}）：输出里没有 must= 要求的 {missing!r}\n{res.out[-1500:]}")
    pg.stats["run"] += 1
    lines = res.out.split("\n") if res.out else []
    if "strip" in kw:
        lines = [re.sub(kw["strip"], "", t) for t in lines]
    if "drop" in kw:
        lines = [t for t in lines if not re.search(kw["drop"], t)]
    if "keep" in kw:
        kept = [t for t in lines if re.search(kw["keep"], t)]
        if len(kept) < len(lines):
            kept.append("\x01（另有 %d 行输出未显示）" % (len(lines) - len(kept)))
        lines = kept
    head, tail = int(kw.get("head", 0)), int(kw.get("tail", 0))
    if (head or tail) and len(lines) > head + tail + 1:
        cut = len(lines) - head - tail
        lines = lines[:head] + ["\x01… 省略 %d 行 …" % cut] + (lines[-tail:] if tail else [])
    if len(lines) > 60:
        pg.warns.append(f"@run `{cmd}` 在页面上占 {len(lines)} 行，考虑 head= / tail= / keep=")
    if kw.get("out") == "0":
        lines = []
    block = term_block([kw.get("show", cmd)], lines, cwd=cwd, tag="实测输出" if lines else "已执行", real=True)
    return block + (f'<p class="runcap">{inline(cap, pg)}</p>' if cap else "")


def d_tree(pg, pos, kw, cap):
    """目录树；note="文件名:说明;…" 给条目加注释，skip= 是要略去的名字（正则）。"""
    root = ROOT / (kw.get("dir") or pos[0])
    if not root.is_dir():
        return pg.error(f"@tree：没有目录 {root}")
    notes = dict(x.split(":", 1) for x in kw.get("note", "").split(";") if ":" in x)
    skip = re.compile(kw.get("skip", r"^(build|obj_dir|sim_build|__pycache__|\..*|SOURCE\.txt)$"))
    depth = int(kw.get("depth", 2))
    rows: list[tuple[str, str]] = [(str(root.relative_to(ROOT)) + "/", kw.get("title", ""))]

    def walk(d: Path, prefix: str, level: int) -> None:
        kids = [p for p in sorted(d.iterdir(), key=lambda p: (p.is_dir(), p.name)) if not skip.match(p.name)]
        for i, p in enumerate(kids):
            last = i == len(kids) - 1
            rows.append((prefix + ("└─ " if last else "├─ ") + p.name + ("/" if p.is_dir() else ""), notes.pop(p.name, "")))
            if p.is_dir() and level < depth:
                walk(p, prefix + ("   " if last else "│  "), level + 1)
    walk(root, "", 1)
    if notes:
        return pg.error(f"@tree：note= 里的 {', '.join(notes)} 在 {root.name} 里不存在")
    w = max(len(a) for a, b in rows if b or True)
    body = "\n".join(f'{escape(a)}{" " * (min(w, 34) - len(a) + 3)}<span class="tk-c">{escape(b)}</span>' if b else escape(a) for a, b in rows)
    return f'<div class="code tree"><div class="bar"><span class="file">目录</span><span class="lang">文件</span></div><pre><code>{body}</code></pre></div>'


def d_widget(pg, pos, kw, cap):
    name = pos[0]
    if not (ROOT / "src" / "widgets" / f"{name}.js").exists():
        return pg.error(f"@widget {name}：没有 src/widgets/{name}.js")
    pg.widgets.add(name)
    pg.stats["widget"] += 1
    hd = f'<div class="hd"><span class="tag">动手试</span>{inline(cap, pg)}</div>' if cap else ""
    return (f'<div class="widget" data-w="{name}" data-args="{escape(json.dumps(kw, ensure_ascii=False))}">{hd}'
            f'<div class="w-body"><noscript>这个部件需要浏览器开启 JavaScript。</noscript></div></div>')


def d_gen(pg, pos, kw, cap):
    fn = pg.book.gens.get(pos[0])
    if fn is None:
        return pg.error(f"@gen {pos[0]}：没有这个生成器（src/gens 里用 @gen(\"{pos[0]}\") 登记）")
    out = fn(pg, pos[1:], kw, cap)
    if cap and isinstance(out, str) and out.lstrip().startswith('<div class="tbl') and "<figure" not in out:      # 只返回一张表的生成器：说明文字放在表格下面
        text = inline(cap, pg)
        if text not in out:
            out += f'<p class="tblcap">{text}</p>'
    return out


DIRECTIVES = {"fig": d_fig, "scene": d_scene, "wave": d_wave, "sch": d_sch, "code": d_code, "file": d_file, "run": d_run, "img": d_img, "tree": d_tree,
              "widget": d_widget, "gen": d_gen}


# ─────────────────────────────── 容器 ───────────────────────────────
def c_box(kind):
    def make(pg, arg, body):
        title = inline(arg, pg) if arg else ""
        return f'<div class="box {kind}"><div class="hd"><span class="tag">{BOX[kind]}</span>{title}</div>{blocks(body, pg)}</div>'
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
    if len(parts) != 2:
        return pg.error(f"::: predict {arg}：要用一行 --- 隔开问题和答案")
    return (f'<div class="predict"><div class="hd"><span class="tag">先猜后看</span>{inline(arg, pg)}</div>{blocks(parts[0], pg)}'
            f'<details><summary>想好了，看答案</summary><div class="ans">{blocks(parts[1], pg)}</div></details></div>')


def c_lab(pg, arg, body):
    pg.lab_n += 1
    pg.stats["lab"] += 1
    saved, title = pg.cwd, arg
    m = re.match(r"^(\S+)\s+(.*)$", arg)
    if m and m.group(1).isascii() and (ROOT / m.group(1)).is_dir():
        pg.cwd, title = m.group(1), m.group(2)
    m = re.match(r"^(.*?)\s*\{#([\w-]+)\}$", title)
    ident = f"lab-{pg.lab_n}"
    no = f"{pg.no}.{pg.lab_n}" if pg.no else str(pg.lab_n)
    if m:
        title, ident = m.group(1), f"lab-{m.group(2)}"
        pg.labels[f"lab:{m.group(2)}"] = (f"实验 {no}", ident)
    was, pg.in_lab = pg.in_lab, True
    inner = blocks(body, pg)
    pg.in_lab = was
    out = (f'<section class="lab" id="{ident}"><div class="hd"><span class="no">实验 {no}</span><h3>{inline(title, pg)}</h3>'
           f'<span class="dir">{escape(pg.cwd)}/</span></div><div class="in">{inner}</div></section>')
    pg.cwd = saved
    return out


def c_key(pg, arg, body):
    return f'<section class="key" id="key"><div class="hd">{inline(arg or "本章要点", pg)}</div>{blocks(body, pg)}</section>'


def c_check(pg, arg, body):
    items = [re.sub(r"^[-*]\s+", "", t.strip()) for t in body if t.strip()]
    lis = "".join(f'<li><label><input type="checkbox" data-k="{pg.ch["id"]}.{i}"><span>{inline(t, pg)}</span></label></li>' for i, t in enumerate(items))
    return (f'<section class="selfcheck" id="check"><div class="hd">{inline(arg or "学完自查", pg)}<small>说得出、做得到才打勾；打不了勾的，回到对应的小节</small></div>'
            f'<ul>{lis}</ul></section>')


def c_quiz(pg, arg, body):
    """? 题目 / - 错的选项 / + 对的选项 / = 填空题的答案 | 另一种写法 / ! 解析"""
    items, cur = [], None
    for line in body:
        t = line.strip()
        if t.startswith("? "):
            cur = {"q": t[2:], "opts": [], "fill": None, "why": "", "more": []}
            items.append(cur)
        elif cur is None or not t:
            continue
        elif t[:2] in ("- ", "+ ") and not cur["why"]:
            cur["opts"].append((t[2:], t[0] == "+"))
        elif t.startswith("= "):
            cur["fill"] = [x.strip() for x in t[2:].split("|")]
        elif t.startswith("! "):
            cur["why"] = t[2:]
        elif cur["why"]:
            cur["why"] = join_lines([cur["why"], t])
        elif not cur["opts"]:
            cur["q"] = join_lines([cur["q"], t])
    out = []
    for it in items:
        pg.q_n += 1
        pg.stats["quiz"] += 1
        if it["fill"] is not None:
            ask = (f'<div class="fill"><input type="text" autocomplete="off" spellcheck="false" data-a="{escape("|".join(it["fill"]))}" placeholder="填答案，回车">'
                   '<button type="button">核对</button><button type="button" class="give">看答案</button></div>')
        else:
            ask = "".join(f'<label><input type="radio" name="q{pg.q_n}" value="{int(ok)}"><span>{inline(text, pg)}</span></label>' for text, ok in it["opts"])
            if sum(ok for _, ok in it["opts"]) != 1:
                pg.errors.append(f"自测题需要恰好一个正确选项：{it['q']}")
        if not it["why"]:
            pg.errors.append(f"自测题没有解析：{it['q']}")
        out.append(f'<div class="q"><p class="qt">{pg.q_n}. {inline(it["q"], pg)}</p>{ask}<div class="why"><b>解析</b>　{inline(it["why"], pg)}</div></div>')
    return f'<section class="quiz" id="quiz"><div class="hd">{inline(arg or "自测", pg)}<small>答完立即看解析</small></div>{"".join(out)}</section>'


EX_HEAD = re.compile(r"^(\S+)\s+(★{1,3})\s+(.*)$")


def c_ex(pg, arg, body):
    """::: ex 名字 ★★ 标题；正文、+++ 提示（可以有几段）、+++ 解答。名字写 - 表示没有自动检查。"""
    m = EX_HEAD.match(arg)
    if not m:
        return pg.error(f"::: ex {arg}：写法是“::: ex 名字 ★★ 标题”，没有自动检查的练习名字写 -")
    name, stars, title = m.groups()
    pg.ex_n += 1
    pg.stats["ex"] += 1
    no = f"{pg.no}.{pg.ex_n}" if pg.no else str(pg.ex_n)
    parts: list[tuple[str, list[str]]] = [("题目", [])]
    for line in body:
        mm = re.match(r"^\+\+\+\s*(提示|解答)\s*$", line.strip())
        if mm:
            parts.append((mm.group(1), []))
        else:
            parts[-1][1].append(line)
    if not any(k == "解答" for k, _ in parts):
        pg.errors.append(f"练习 {no}（{title}）没有 +++ 解答")
    ident = f"ex-{name}" if name != "-" else f"ex-{pg.ex_n}"
    chk = ""
    if name != "-":
        pg.labels[f"ex:{name}"] = (f"练习 {no}", ident)
        folder = pg.ch.get("exdir", pg.ch["dir"])
        mk = ROOT / folder / "Makefile"
        if mk.exists() and re.search(r"include .*(common|cpu|grade)\.mk", mk.read_text(encoding="utf-8")):
            cmd, where = f"make grade-{name}", f"<small>在 {escape(folder)} 里运行</small>"
        else:
            cmd, where = f"python3 tools/grade.py {pg.ch['id']} {name}", "<small>在课程的根目录里运行</small>"
        chk = (f'<div class="exrun"><span class="st" data-ex="{pg.ch["id"]}/{name}">未做</span><code>{escape(cmd)}</code>{where}'
               f'<button type="button" class="copy" data-copy="{escape(cmd)}">复制</button></div>')
    out, hint_n = [blocks(parts[0][1], pg), chk], 0
    n_hint = sum(k == "提示" for k, _ in parts)
    for kind, lines in parts[1:]:
        if kind == "提示":
            hint_n += 1
            lab = f"提示 {hint_n}" if n_hint > 1 else "提示"
            out.append(f'<details class="hint"><summary>{lab}</summary><div class="in">{blocks(lines, pg)}</div></details>')
        else:
            out.append(f'<details class="sol"><summary>参考解答</summary><div class="in">{blocks(lines, pg)}</div></details>')
    return (f'<div class="ex" id="{ident}"><div class="hd"><span class="tag">练习 {no}</span><b>{inline(title, pg)}</b>'
            f'<span class="stars" title="{["", "基础", "应用", "挑战"][len(stars)]}">{stars}<i>{"★" * (3 - len(stars))}</i></span></div>{"".join(out)}</div>')


def c_pits(pg, arg, body):
    """| 看到的现象 | 多半是因为 | 怎么办 |   每行一条，不写表头。会汇总进排错手册。"""
    rows = [_cells(t.strip().strip("|")) for t in body if t.strip().startswith("|")]
    for r in rows:
        if len(r) != 3:
            return pg.error(f"::: pits 每行要三列：{' | '.join(r)[:80]}")
    trs = "".join(f"<tr><td>{inline(a, pg)}</td><td>{inline(b, pg)}</td><td>{inline(c, pg)}</td></tr>" for a, b, c in rows)
    return (f'<section class="pits" id="pits"><div class="hd">{inline(arg or "常见错误", pg)}<small>全书的汇总在 {pg.book.xref(pg, "trouble", "", "排错手册")}</small></div>'
            f'<div class="tbl"><table><thead><tr><th>看到什么</th><th>多半是因为</th><th>怎么办</th></tr></thead><tbody>{trs}</tbody></table></div></section>')


def c_terms(pg, arg, body):
    """id | English | 中文 | 解释   每行一条。会汇总进术语表；正文里用 {t:id} 引用。"""
    rows = []
    for t in body:
        if t.strip():
            c = [x.strip() for x in t.split("|", 3)]
            if len(c) != 4:
                return pg.error(f"::: terms 每行四段（id | English | 中文 | 解释）：{t[:80]}")
            rows.append(c)
    trs = "".join(f'<tr id="term-{i}"><td><b>{inline(en, pg)}</b></td><td>{inline(zh, pg)}</td><td>{inline(d, pg)}</td></tr>' for i, en, zh, d in rows)
    return (f'<section class="terms" id="terms"><div class="hd">{inline(arg or "本章新词", pg)}<small>全书的汇总在 {pg.book.xref(pg, "glossary", "", "术语表")}</small></div>'
            f'<div class="tbl"><table><thead><tr><th>英文</th><th>中文</th><th>一句话</th></tr></thead><tbody>{trs}</tbody></table></div></section>')


def c_cards(pg, arg, body):
    """问题 :: 答案   每行一张。会汇总进“复习卡片”页。"""
    cards = []
    for t in body:
        if t.strip():
            q, sep, a = t.partition(" :: ")
            if not sep:
                return pg.error(f"::: cards 每行写成“问题 :: 答案”：{t[:80]}")
            cards.append((q.strip(), a.strip()))
    pg.stats["card"] += len(cards)
    html = "".join(f'<button type="button" class="card"><span class="f">{inline(q, pg)}</span><span class="b">{inline(a, pg)}</span></button>' for q, a in cards)
    return (f'<details class="fold cards" id="cards"><summary><span class="tag">复习卡片</span>{len(cards)} 张，点一下翻面'
            f'<small>全书的卡片按间隔重复的办法安排在 {pg.book.xref(pg, "cards", "", "复习页")}</small></summary><div class="in cardgrid">{html}</div></details>')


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
    parts = _split(body, "+++")
    cls = "vs bad" if arg.strip() == "bad" else "vs"
    return f'<div class="{cls}">' + "".join(f'<div class="col">{blocks(p, pg)}</div>' for p in parts) + "</div>"


def c_wide(pg, arg, body):
    return f'<div class="wide">{blocks(body, pg)}</div>'


def c_html(pg, arg, body):
    return "\n".join(body)


CONTAINERS = {**{k: c_box(k) for k in BOX}, "deep": c_deep, "fold": c_fold, "predict": c_predict, "lab": c_lab, "key": c_key, "check": c_check,
              "quiz": c_quiz, "ex": c_ex, "pits": c_pits, "terms": c_terms, "cards": c_cards, "cols": c_cols, "vs": c_vs, "wide": c_wide, "html": c_html}

# ─────────────────────────────── 块 ───────────────────────────────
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


def find_end(lines: list[str], i: int) -> int:
    """第 i 行打开的容器在哪一行结束（返回 ::: 那一行的下标；没有就返回末尾）。"""
    fence = re.match(r"^\s*(:{3,})", lines[i]).group(1)
    depth, j, code = 1, i + 1, False
    while j < len(lines):
        t = lines[j]
        if t.lstrip().startswith("```"):
            code = not code
        elif not code:
            if re.match(rf"^\s*{fence}\s*[a-z]+", t) and not t.lstrip().startswith(fence + ":"):
                depth += 1
            elif t.strip() == fence:
                depth -= 1
                if depth == 0:
                    return j
        j += 1
    return j


def blocks(lines: list[str], pg: Page) -> str:
    out: list[str] = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            info = line[3:].strip()
            j = i + 1
            while j < n and not lines[j].startswith("```"):
                j += 1
            src = "\n".join(lines[i + 1:j])
            lang, _, title = info.partition(" ")
            lang = lang or "text"
            if lang_of(lang) == "sh":
                out.append(term_block(src.split("\n"), None, tag=title.strip() or "命令"))
            elif lang == "out":
                out.append(term_block([], src.split("\n"), tag=title.strip() or "输出"))
            else:
                out.append(code_block(src, lang, title.strip()))
            i = j + 1
            continue
        m = re.match(r"^(:{3,})\s*([a-z]+)\s*(.*)$", line)
        if m:
            j = find_end(lines, i)
            if j >= n:
                pg.errors.append(f"容器没有结束：{line.strip()[:60]}")
            fn, arg, ident = CONTAINERS.get(m.group(2)), m.group(3).strip(), ""
            mm = re.match(r"^(.*?)\s*\{#([\w-]+)\}$", arg) if m.group(2) in (*BOX, "deep", "fold", "predict") else None
            if mm:                                 # 提示框、折叠块的标题后面也可以写 {#id}，好让别处链接过来
                arg, ident = mm.group(1), mm.group(2)
            html = fn(pg, arg, lines[i + 1:j]) if fn else pg.error(f"未知容器 ::: {m.group(2)}")
            out.append(re.sub(r"^<(\w+)", rf'<\1 id="{ident}"', html, count=1) if ident else html)
            i = j + 1
            continue
        m = re.match(r"^@([a-z]+)\b\s*(.*)$", line)
        if m and m.group(1) in DIRECTIVES:
            rest = m.group(2)
            while rest.endswith("\\") and i + 1 < n:
                i += 1
                rest = rest[:-1] + " " + lines[i].strip()
            args, _, cap = rest.partition(" :: ")
            try:
                pos, kw = parse_args(args)
                out.append(DIRECTIVES[m.group(1)](pg, pos, kw, cap.strip()))
            except Exception as exc:  # noqa: BLE001 - 写进页面和构建日志
                out.append(pg.error(f"@{m.group(1)} {args}\n{type(exc).__name__}: {exc}"))
            i += 1
            continue
        m = re.match(r"^(#{1,3})\s+(.*?)(?:\s*\{#([\w-]+)\})?\s*$", line)
        if m:
            level, title, ident = len(m.group(1)), m.group(2), m.group(3)
            if level == 1:
                pg.sec_n += 1
                pg.sub_n = 0
                ident = ident or f"s{pg.sec_n}"
                pg.sections.append((ident, plain(title), 1))
                sn = f"{pg.no}.{pg.sec_n}" if pg.no else f"{pg.sec_n}"
                out.append(f'<h2 id="{ident}"><span class="sn">{sn}</span><span>{inline(title, pg)}</span></h2>')
            else:
                pg.sub_n += 1
                ident = ident or f"s{pg.sec_n}-{pg.sub_n}"
                if level == 2:
                    pg.sections.append((ident, plain(title), 2))
                tag = "h3" if level == 2 else "h4"
                out.append(f'<{tag} id="{ident}">{inline(title, pg)}</{tag}>')
            i += 1
            continue
        if line.startswith("|"):
            j = i
            while j < n and lines[j].startswith("|"):
                j += 1
            out.append(table(lines[i:j], pg))
            i = j
            continue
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
        j = i + 1
        while j < n and lines[j].strip() and not START_RE.match(lines[j]):
            j += 1
        if re.match(r"\s*@(" + "|".join(DIRECTIVES) + r")\b", line) or re.match(r"\s*\d+\.\s*$", line) or line.strip() == ":::":
            pg.error(f"这一行没有被识别成指令 / 列表项 / 容器结尾，而是当成了正文：{line.strip()[:80]}")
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
    """按 | 切一行表格；转义的 \\|、[[链接|文字]]、{t:词|文字} 和反引号里的 | 不算分隔。"""
    out, cur, depth, tick, k = [], "", 0, False, 0
    while k < len(line):
        two = line[k:k + 2]
        if two == "\\|":
            cur += two
            k += 2
            continue
        ch = line[k]
        if ch == "`":
            tick = not tick
        elif not tick and (two == "[[" or line[k:k + 3] == "{t:"):
            depth += 1
        elif not tick and (two == "]]" or (ch == "}" and depth)):
            depth -= 1
            if two == "]]":
                cur += two
                k += 2
                continue
        if ch == "|" and depth <= 0 and not tick:
            out.append(cur)
            cur = ""
        else:
            cur += ch
        k += 1
    out.append(cur)
    return [c.strip().replace("\\|", "|") for c in out]


def table(lines: list[str], pg: Page) -> str:
    rows = [_cells(t.strip()[1:].rstrip()[:-1] if t.strip().endswith("|") else t.strip()[1:]) for t in lines]
    align = [""] * len(rows[0])
    body = rows[1:]
    if len(rows) > 1 and all(re.fullmatch(r":?-{2,}:?", c) for c in rows[1]):
        for k, c in enumerate(rows[1]):
            align[k] = "c" if c.startswith(":") and c.endswith(":") else "r" if c.endswith(":") else ""
        body = rows[2:]
    for r in body:
        if len(r) != len(rows[0]):
            pg.errors.append(f"表格这一行有 {len(r)} 格，表头有 {len(rows[0])} 格：{' | '.join(r)[:80]}")

    def cell(tag: str, k: int, text: str) -> str:
        cls = align[k] if k < len(align) else ""
        if text in ("✓", "✗"):
            cls = (cls + " " + ("yes" if text == "✓" else "no")).strip()
        return f'<{tag}{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{inline(text, pg)}</{tag}>'

    head = "" if not any(rows[0]) else "<thead><tr>" + "".join(cell("th", k, c) for k, c in enumerate(rows[0])) + "</tr></thead>"
    trs = "".join("<tr>" + "".join(cell("td", k, c) for k, c in enumerate(r)) + "</tr>" for r in body)
    return f'<div class="tbl"><table>{head}<tbody>{trs}</tbody></table></div>'


def render(text: str, pg: Page) -> str:
    html = blocks(text.replace("\t", "    ").split("\n"), pg)
    return resolve_labels(html, pg)
