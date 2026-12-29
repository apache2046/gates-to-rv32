#!/usr/bin/env python3
"""生成教程网页。

    python3 tools/book/build.py                 全书（多进程）
    python3 tools/book/build.py fsm timing      只构建这几章（写章的 id，见 src/book.py）
    python3 tools/book/build.py --fresh fsm     不用缓存，把命令重新跑一遍
    python3 tools/book/build.py --list          列出全部章和它们的状态
    python3 tools/book/build.py -j 4            限制同时构建的章数（默认 6）

书稿在 src/ch/<id>.txt，图在 src/figs/，生成器在 src/gens/，小部件在 src/widgets/；输出是 index.html 和 book/*.html。
每一页都是自包含的一个文件：样式、脚本、图和命令输出都在里面。搜索索引 book/search.js 和练习进度 book/progress.js 另外存放。
任何命令失败、输出里缺了书稿要求的内容、链接指到不存在的地方，都算构建错误。
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from html import escape, unescape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import markup  # noqa: E402
from estimate import estimate  # noqa: E402
import reg  # noqa: E402
import runner  # noqa: E402
from env import ROOT, tool_env  # noqa: E402
from figlib import defs_svg  # noqa: E402

SRC = ROOT / "src"
OUT = ROOT / "book"
STATE = ROOT / "build" / "pages"          # 每一章构建后留下的 json：节、锚点、搜索文本、统计
ICON = {
    "theme": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.2 5.2l1.6 1.6M17.2 17.2l1.6 1.6M5.2 18.8l1.6-1.6M17.2 6.8l1.6-1.6"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    "find": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>',
    "tick": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
}
LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="1.5" y="1.5" width="29" height="29" rx="6" fill="var(--brand)"/>'
        '<path d="M7 22V10h5.2a3.6 3.6 0 0 1 0 7.2H7m5 0 4 4.8" fill="none" stroke="#fff" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M18.5 20.5h2.6v-9h3v9h2.4" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" opacity=".92"/></svg>')
EARLY_THEME = ("(function(){try{var t=localStorage.getItem('svrv.theme');if(!t&&window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches)t='dark';"
               "if(t)document.documentElement.setAttribute('data-theme',t);}catch(e){}})();")
LEVEL = {1: "入门", 2: "进阶", 3: "深入"}


# ───────────────────────── 全书登记表与预扫描 ─────────────────────────
class Book:
    def __init__(self, load_figs: bool = True):
        sys.path.insert(0, str(SRC))
        self.meta = importlib.import_module("book")
        self.title, self.subtitle = self.meta.TITLE, self.meta.SUBTITLE
        self.parts, self.chapters = self.meta.PARTS, self.meta.CHAPTERS
        self._number()
        self.by_id = {c["id"]: c for c in self.chapters}
        self.terms: dict[str, dict] = {}
        self.cards: list[dict] = []
        self.pits: list[dict] = []
        self.exercises: list[dict] = []
        self._scan()
        self.css = (HERE / "theme.css").read_text(encoding="utf-8")
        self.js = (HERE / "app.js").read_text(encoding="utf-8")
        self.figs, self.gens = reg.FIGS, reg.GENS
        self.links: list[tuple[str, str, str]] = []          # (从哪一章, 到哪一章, 锚点)
        self.local_refs: list[tuple[str, str]] = []
        self.pages: dict[str, markup.Page] = {}
        if load_figs:
            for sub in ("figs", "gens"):
                for f in sorted((SRC / sub).glob("*.py")):
                    try:
                        importlib.import_module(f"{sub}.{f.stem}")
                    except Exception as exc:  # noqa: BLE001 - 别人那一章的图写坏了，不该拦住这一章
                        print(f"  ⚠ src/{sub}/{f.name} 载入失败：{type(exc).__name__}: {exc}", flush=True)

    def _number(self) -> None:
        """章号、项目号、附录号都按登记的先后自动编。文件名带上编号，方便在文件夹里按次序看。"""
        n = p = a = 0
        for c in self.chapters:
            kind = c.setdefault("kind", "chapter")
            if kind == "chapter":
                n += 1
                c["no"], c["label"], c["file"] = str(n), f"第 {n} 章", f"{n:02d}-{c['id']}.html"
            elif kind == "project":
                p += 1
                c["no"], c["label"], c["file"] = f"P{p}", f"项目 {p}", f"p{p}-{c['id']}.html"
            elif kind == "appendix":
                a += 1
                c["no"], c["label"], c["file"] = f"A{a}", f"附录 A{a}", f"a{a}-{c['id']}.html"
            else:                                             # special：学习指南、复习卡片、实验台
                c["no"], c["label"], c["file"] = "", "", f"{c['id']}.html"
            c["src"] = SRC / "ch" / f"{c['id']}.txt"
            c["ready"] = c["src"].exists()

    def _scan(self) -> None:
        """先把全部书稿过一遍：收集术语、复习卡片、常见错误。不运行任何命令。"""
        for c in self.chapters:
            if not c["ready"]:
                continue
            text = c["src"].read_text(encoding="utf-8")
            if c["kind"] == "chapter":                        # 用时从书稿算；登记表里的数只用于还没有写的章和项目
                c["minutes"], c["exmin"] = estimate(text)
            lines = text.split("\n")
            i = n_ex = 0
            for t in lines:
                m = re.match(r"^\s*:::\s*ex\s+(\S+)\s+(★{1,3})\s+(.*)$", t)
                if m:
                    n_ex += 1
                    if m.group(1) != "-":
                        self.exercises.append({"ch": c["id"], "name": m.group(1), "no": f"{c['no']}.{n_ex}" if c["no"] else str(n_ex),
                                               "title": markup.plain(m.group(3)), "stars": len(m.group(2)), "dir": c.get("exdir", c["dir"])})
            while i < len(lines):
                m = re.match(r"^\s*:::\s*(terms|cards|pits)\b", lines[i])
                if not m:
                    i += 1
                    continue
                j = markup.find_end(lines, i)
                for t in lines[i + 1:j]:
                    t = t.strip()
                    if not t:
                        continue
                    if m.group(1) == "terms":
                        p = [x.strip() for x in t.split("|", 3)]
                        if len(p) == 4:
                            if p[0] in self.terms:
                                self.terms[p[0]].setdefault("dup", []).append(c["id"])
                            else:
                                self.terms[p[0]] = {"id": p[0], "en": p[1], "zh": p[2], "def": p[3], "ch": c["id"]}
                    elif m.group(1) == "cards" and " :: " in t:
                        q, _, a = t.partition(" :: ")
                        self.cards.append({"q": q.strip(), "a": a.strip(), "ch": c["id"]})
                    elif m.group(1) == "pits" and t.startswith("|"):
                        p = markup._cells(t.strip("|"))
                        if len(p) == 3:
                            self.pits.append({"see": p[0], "why": p[1], "do": p[2], "ch": c["id"]})
                i = j + 1

    # ── 链接 ──
    def href(self, from_id: str, to_id: str) -> str:
        if to_id == "index":
            return "index.html" if from_id == "index" else "../index.html"
        f = self.by_id[to_id]["file"]
        return f"book/{f}" if from_id == "index" else f

    def xref(self, pg, target: str, anchor: str, text: str | None) -> str:
        if target != "index" and target not in self.by_id:
            pg.errors.append(f"[[{target}]]：没有这一章")
            return f"<mark>?{target}</mark>"
        if target == "index":
            return f'<a href="{self.href(pg.ch["id"], "index")}{anchor}">{text or "首页"}</a>'
        c = self.by_id[target]
        if anchor:
            self.links.append((pg.ch["id"], target, anchor[1:]))
        label = text or (f"{c['label']}《{c['short']}》" if c["label"] else f"《{c['short']}》")
        return f'<a href="{self.href(pg.ch["id"], target)}{anchor}">{label}</a>'

    def term(self, pg, tid: str, text: str | None) -> str:
        t = self.terms.get(tid)
        if t is None:
            pg.errors.append(f"{{t:{tid}}}：没有哪一章的 ::: terms 定义过它")
            return f"<mark>?{tid}</mark>"
        gloss = f"{self.href(pg.ch['id'], 'glossary')}#t-{tid}" if "glossary" in self.by_id else "#"
        tip = f"{markup.plain(t['en'])}（{markup.plain(t['zh'])}）：{markup.plain(t['def'])}"
        return f'<a class="term" href="{gloss}" data-tip="{escape(tip)}">{text or escape(t["en"])}</a>'

    # ── 页面外壳 ──
    def nav(self, cur: str) -> str:
        o = [f'<a class="home{" on" if cur == "index" else ""}" href="{self.href(cur, "index")}">教程首页</a>']
        cur_part = self.by_id[cur]["part"] if cur in self.by_id else ""
        for part in self.parts:
            chs = [c for c in self.chapters if c["part"] == part["id"]]
            if not chs:
                continue
            o.append(f'<details{" open" if part["id"] == cur_part or cur == "index" and part is self.parts[0] else ""}><summary><i>{part["no"]}</i>{escape(part["title"])}<small data-part="{part["id"]}"></small></summary>')
            for c in chs:
                cls = "ch" + (" on" if c["id"] == cur else "") + ("" if c["ready"] else " off") + (" proj" if c["kind"] == "project" else "")
                href = f' href="{self.href(cur, c["id"])}"' if c["ready"] else ""
                o.append(f'<a class="{cls}" data-ch="{c["id"]}"{href}><b>{c["no"] or "·"}</b><span>{escape(c["short"])}</span></a>')
            o.append("</details>")
        return "".join(o)

    def shell(self, cur: str, title: str, crumb: str, body: str, widgets: set[str], rail: str = "", extra_css: str = "") -> str:
        wjs = "".join((SRC / "widgets" / f"{w}.js").read_text(encoding="utf-8") + "\n" for w in sorted(widgets))
        if wjs:
            wjs = "window.LAB = window.LAB || {}; window.LAB_WIDGETS = window.LAB_WIDGETS || {};\n" + wjs
        base = "book/" if cur == "index" else ""
        guide = f'<a class="top" href="{self.href(cur, "guide")}">学习指南</a>' if self.by_id.get("guide", {}).get("ready") else ""
        play = f'<a class="top" href="{self.href(cur, "playground")}">RV32 实验台</a>' if self.by_id.get("playground", {}).get("ready") else ""
        cards = f'<a class="top" href="{self.href(cur, "cards")}">复习卡片</a>' if self.by_id.get("cards", {}).get("ready") else ""
        return f"""<!doctype html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<script>{EARLY_THEME}</script>
<style>
{self.css}{extra_css}
</style>
</head>
<body data-page="{cur}" data-base="{base}">
{defs_svg()}
<header class="topbar">
<button type="button" class="iconbtn" id="menu-btn" aria-label="目录">{ICON["menu"]}</button>
<a class="brand" href="{self.href(cur, "index")}">{LOGO}<span>{escape(self.title)}</span></a>
<span class="crumb">{crumb}</span><span class="spacer"></span>
{guide}{play}{cards}
<button type="button" class="find" id="find-btn">{ICON["find"]}<span>搜索全书</span><kbd>/</kbd></button>
<button type="button" class="iconbtn" id="theme-btn" aria-label="切换深浅色" title="切换深浅色">{ICON["theme"]}</button>
</header>
<div class="readbar"></div>
<nav class="side" aria-label="教程目录">{self.nav(cur)}</nav>
<main>
{body}
</main>
{rail}
<script>
{wjs}{self.js}
</script>
<script src="{base}progress.js" onerror="this.remove()"></script>
</body>
</html>
"""

    def colophon(self) -> str:
        return ('<footer class="colophon">这一页的终端输出、波形、原理图和数据图，是构建网页时运行随课代码得到的；你在自己的电脑上敲同样的命令，应当看到同样的结果。'
                f'<br>构建所用工具：{" · ".join(f"<code>{escape(v)}</code>" for v in versions())} · 构建日期 {time.strftime("%Y-%m-%d")}</footer>')

    # ── 章页 ──
    def build_chapter(self, c: dict) -> markup.Page:
        pg = markup.Page(self, c)
        body = markup.render(c["src"].read_text(encoding="utf-8"), pg)
        part = next(p for p in self.parts if p["id"] == c["part"])
        kind = c["kind"]
        chips = []
        if c.get("level") and kind in ("chapter", "project"):
            chips.append(f'<span class="chip lv{c["level"]}">{LEVEL[c["level"]]}</span>')
        if c.get("minutes"):
            h = c["minutes"] / 60
            chips.append(f'<span class="chip">约 <b>{h:.1f}</b> 小时</span>'.replace(".0<", "<"))
        s = pg.stats
        for n, unit in ((s["lab"], "个实验"), (pg.fig_n, "张图"), (s["quiz"], "道自测题"), (s["ex"], "道练习")):
            if n:
                more = f'，另约 <b>{c["exmin"] / 60:.1f}</b> 小时'.replace(".0<", "<") if unit == "道练习" and c.get("exmin") else ""
                chips.append(f'<span class="chip"><b>{n}</b> {unit}{more}</span>')
        tools = "".join(f'<span class="chip tool">{escape(t)}</span>' for t in c.get("tools", []))
        goals = "".join(f"<li>{markup.inline(g, pg)}</li>" for g in c.get("goals", []))
        needs = " · ".join(self.xref(pg, x, "", None) for x in c.get("needs", []))
        where = f'第{part["no"]}篇　{escape(part["title"])}' if part.get("no") not in (None, "", "附") else escape(part["title"])
        hero = (f'<header class="hero"><div class="kicker"><span class="no">{c["label"] or escape(part["title"])}</span>'
                f'{f"<span>{where}</span>" if c["label"] else ""}</div>'
                f'<h1>{escape(c["title"])}</h1><p class="lead">{markup.inline(c["lead"], pg)}</p>'
                + (f'<div class="meta">{"".join(chips)}{tools}</div>' if chips or tools else "")
                + (f'<div class="goals"><b>{"验收标准" if kind == "project" else "学完这一章，你能"}</b><ul>{goals}</ul></div>' if goals else "")
                + (f'<div class="needs"><b>需要先学</b>{needs}</div>' if needs else "") + "</header>")
        flow = [x for x in self.chapters if x["ready"] and x["kind"] != "special"]
        pager = done = ""
        if c in flow:
            k = flow.index(c)
            prev, nxt = (flow[k - 1] if k else None), (flow[k + 1] if k + 1 < len(flow) else None)
            pager = '<nav class="pager">' + (
                f'<a href="{prev["file"]}" rel="prev"><small>← 上一篇：{prev["label"]}</small><b>{escape(prev["short"])}</b></a>' if prev
                else '<a href="../index.html"><small>← 返回</small><b>教程首页</b></a>') + (
                f'<a class="next" href="{nxt["file"]}" rel="next"><small>下一篇：{nxt["label"]} →</small><b>{escape(nxt["short"])}</b></a>' if nxt
                else '<a class="next" href="../index.html"><small>回到 →</small><b>教程首页</b></a>') + "</nav>"
            if kind != "appendix":
                done = f'<button type="button" class="done-btn" data-id="{c["id"]}" aria-pressed="false">{ICON["tick"]}<span>标记为已学完</span></button>'
        rail = ""
        if pg.sections:
            rail = '<aside class="rail"><b>本页</b>' + "".join(f'<a class="l{lv}" href="#{i}">{escape(t)}</a>' for i, t, lv in pg.sections) + "</aside>"
        crumb = f'{where}<i>/</i>{escape(c["short"])}'
        article = f'<article class="page">{hero}{body}{done}{pager}{self.colophon()}</article>'
        name = f'{c["label"]} {c["title"]}'.strip()
        html = self.shell(c["id"], f"{name} · {self.title}", crumb, article, pg.widgets, rail)
        OUT.mkdir(exist_ok=True)
        write_whole(OUT / c["file"], html)
        self._save_state(c, pg, html, article)
        return pg

    def build_index(self) -> markup.Page:
        c = {"id": "index", "no": "", "dir": ".", "file": "index.html", "label": "", "short": "首页"}
        pg = markup.Page(self, c)
        src = SRC / "ch" / "index.txt"
        body = markup.render(src.read_text(encoding="utf-8"), pg)
        css = (SRC / "index.css").read_text(encoding="utf-8") if (SRC / "index.css").exists() else ""
        article = f'<article class="page home">{body}{self.colophon()}</article>'
        rail = '<aside class="rail"><b>本页</b>' + "".join(f'<a class="l{lv}" href="#{i}">{escape(t)}</a>' for i, t, lv in pg.sections) + "</aside>"
        html = self.shell("index", f"{self.title}：{self.subtitle}", escape(self.subtitle), article, pg.widgets, rail, css)
        write_whole(ROOT / "index.html", html)
        self._save_state(c, pg, html, article)
        return pg

    def _save_state(self, c: dict, pg: markup.Page, html: str, article: str) -> None:
        """留下这一页的锚点、向外的链接、搜索文本和统计，供收尾步骤（查链接、建索引、首页统计）使用。"""
        STATE.mkdir(parents=True, exist_ok=True)
        anchors = sorted(set(re.findall(r'\sid="([^"]+)"', html)))
        known = set(re.findall(r"\.([fstb]-[a-z0-9_]+)", " ".join(re.findall(r"<style>(.*?)</style>", html, re.S))))
        used = {k for m in re.findall(r"<svg.*?</svg>", article, re.S) for v in re.findall(r'class="([^"]+)"', m) for k in v.split() if re.match(r"[fstb]-[a-z]", k)}
        if used - known:                              # 没有定义的颜色画出来是黑的，深色页面上看不见
            pg.warns.append("图里用了没有定义的颜色类：" + "、".join(sorted(used - known)))
        for cid, a in self.local_refs:
            if cid == c["id"] and a not in anchors:
                pg.errors.append(f"[[#{a}|…]]：本页没有这个锚点")
        write_whole(STATE / f"{c['id']}.json", json.dumps({
            "id": c["id"], "file": c["file"], "title": c.get("title", c["short"]), "anchors": anchors,
            "links": [(b, x) for a, b, x in self.links if a == c["id"]], "stats": {**pg.stats, "figs": pg.fig_n}, "sections": pg.sections,
            "search": search_text(c, article), "errors": pg.errors, "warns": pg.warns, "bytes": len(html.encode()),
        }, ensure_ascii=False))


def write_whole(path: Path, text: str) -> None:
    """一次换掉整个文件：几个人同时构建时，谁也不会读到写了一半的内容。"""
    tmp = path.with_name(f".{path.name}.{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


_versions: list[str] | None = None


def versions() -> list[str]:
    """页脚里的工具版本；结果缓存在 build/versions.json（工具目录变了就重新量）。"""
    global _versions
    if _versions is None:
        slot = ROOT / "build" / "versions.json"
        stamp = str((ROOT / ".tools" / "oss-cad-suite" / "VERSION").stat().st_mtime_ns) if (ROOT / ".tools" / "oss-cad-suite" / "VERSION").exists() else "-"
        if slot.exists() and json.loads(slot.read_text())["stamp"] == stamp:
            _versions = json.loads(slot.read_text())["v"]
        else:
            _versions = []
            for cmd, rx in ((["iverilog", "-V"], r"Icarus Verilog version (\S+)"), (["verilator", "--version"], r"Verilator (\S+)"), (["yosys", "-V"], r"Yosys (\S+)"),
                            (["sby", "--version"], r"SBY v?(\S+)")):
                try:
                    out = subprocess.run(cmd, capture_output=True, text=True, env=tool_env(), timeout=60)
                    m = re.search(rx, out.stdout + out.stderr)
                    if m:
                        _versions.append(f"{cmd[0]} {m.group(1)}")
                except OSError:
                    pass
            slot.parent.mkdir(exist_ok=True)
            slot.write_text(json.dumps({"stamp": stamp, "v": _versions}))
    return _versions


def search_text(c: dict, article: str) -> list[list[str]]:
    """把一页按小节切开，去掉标签：[[锚点, 节标题, 文字], …]"""
    art = re.sub(r'<(svg|style|script)\b.*?</\1>', " ", article, flags=re.S)
    art = re.sub(r'<header class="hero">.*?</header>', " ", art, count=1, flags=re.S)
    art = re.sub(r'<(nav|footer|button)\b.*?</\1>', " ", art, flags=re.S)
    parts = re.split(r'<h[23] id="([^"]+)">(.*?)</h[23]>', art, flags=re.S)
    out = []

    def strip(h: str) -> str:
        h = re.sub(r"</(p|li|tr|div|h\d|pre|td|th)>|<br>", " ", h)
        return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", h))).strip()
    lead = strip(parts[0])
    if lead or c.get("lead"):
        out.append(["", "", (markup.plain(c.get("lead", "")) + " " + lead).strip()])
    for i in range(1, len(parts), 3):
        out.append([parts[i], strip(re.sub(r'<span class="sn">.*?</span>', "", parts[i + 1])), strip(parts[i + 2])])
    return out


# ───────────────────────── 收尾：链接、搜索索引、练习清单 ─────────────────────────
def finish(book: Book, whole: bool) -> int:
    pages, bad = {}, 0
    for c in [*book.chapters, {"id": "index", "ready": True}]:
        f = STATE / f"{c['id']}.json"
        if c.get("ready") and f.exists():
            pages[c["id"]] = json.loads(f.read_text(encoding="utf-8"))
    for pid, p in pages.items():
        for to, anchor in p["links"]:
            if to in pages and anchor not in pages[to]["anchors"]:
                bad += 1
                print(f"  ERROR {pid}：链接 [[{to}#{anchor}]] 指向不存在的锚点" + (f"，要写成 [[{to}#lab-{anchor}]]" if f"lab-{anchor}" in pages[to]["anchors"] else ""))
    for t in book.terms.values():
        for ch in t.get("dup", []):
            print(f"  ⚠ 术语 {t['id']} 在 {t['ch']} 和 {ch} 各定义了一次，保留前一个")
    OUT.mkdir(exist_ok=True)
    idx = []
    for c in book.chapters:
        if c["id"] in pages:
            idx.append({"f": c["file"], "n": c["label"], "t": c["short"], "s": pages[c["id"]]["search"]})
    write_whole(OUT / "search.js", "window.LAB_SEARCH=" + json.dumps(idx, ensure_ascii=False, separators=(",", ":")) + ";\n")
    write_whole(ROOT / "404.html", moved({c["id"]: c["file"] for c in book.chapters if c["id"] in pages and c["id"] != "index"}))
    if not (OUT / "progress.js").exists():
        (OUT / "progress.js").write_text("window.LAB_PROGRESS={};\n", encoding="utf-8")
    # 只有构建全书时才清理旧页面；几个作者同时工作，别人的书稿可能是在这次构建开始之后才出现的，所以这里重新看一遍
    keep = {c["file"] for c in book.chapters if c["src"].exists()}
    for f in sorted(OUT.iterdir()) if whole else ():
        if f.name not in keep and f.suffix == ".html" and not f.name.startswith("."):      # .qa-* 是别人正在截图的临时页
            f.unlink()
            print(f"  删除旧页面 book/{f.name}")
    tot: dict[str, int] = {}
    for p in pages.values():
        for k, v in p["stats"].items():
            tot[k] = tot.get(k, 0) + v
    print("合计：" + " · ".join(f"{k} {v}" for k, v in tot.items() if v) + f" · 页面 {len(pages)} · 术语 {len(book.terms)} · 卡片 {len(book.cards)} · 常见错误 {len(book.pits)} · 可自动检查的练习 {len(book.exercises)}")
    return bad


def moved(files: dict[str, str]) -> str:
    """插进新的一章，后面每一章的编号都变，旧网址就打不开了。GitHub Pages 找不到网页时送出这一页：编号不管，按章名找到现在的地址。"""
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>这一页搬走了</title>
<style>body{font:17px/1.8 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;max-width:36em;margin:18vh auto 0;padding:0 1.5em;color:#1f2933;background:#fff}a{color:#1d5fa8}@media (prefers-color-scheme:dark){body{color:#dde3ea;background:#14181d}a{color:#7db4ee}}</style>
</head>
<body>
<h1>这一页搬走了</h1>
<p id="say">书里加了新的章节，后面的编号跟着变了。从<a id="home" href="/gates-to-rv32/">目录</a>找它吧。</p>
<script>
(function () {
  'use strict';
  var FILES = """ + json.dumps(files, ensure_ascii=False, separators=(",", ":")) + """;
  function where(path) {                                       /* 旧网址 → 新网址；认不出来就是 null */
    var m = /^(.*\\/)book\\/(?:[0-9a-z]+-)?([a-z0-9_]+)(?:\\.html)?$/.exec(path);
    return m && Object.prototype.hasOwnProperty.call(FILES, m[2]) ? m[1] + 'book/' + FILES[m[2]] : null;
  }
  var path = location.pathname, to = where(path), home = /^(.*\\/)book\\//.exec(path);
  if (home) document.getElementById('home').href = home[1];
  if (to && to !== path) location.replace(to + location.search + location.hash);
})();
</script>
</body>
</html>
"""


def report(c: dict, pg: markup.Page, secs: float) -> str:
    s = pg.stats
    size = (OUT / c["file"]).stat().st_size if c["id"] != "index" else (ROOT / "index.html").stat().st_size
    out = [f'{c["id"]:<12} {c["file"]:<24} {size / 1024:6.0f} KB  图 {pg.fig_n:<3} 实验 {s["lab"]:<2} 实测 {s["run"]:<3} 代码 {s["code"]:<3} 自测 {s["quiz"]:<2} 练习 {s["ex"]:<2} {secs:6.1f}s']
    out += ["  ERROR " + e.replace("\n", "\n        ") for e in pg.errors]
    out += ["  ⚠ " + w for w in pg.warns]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--one", action="store_true", help=argparse.SUPPRESS)     # 子进程用：只构建这一章，不做收尾
    ap.add_argument("-j", type=int, default=6)
    a = ap.parse_args(argv)
    t0 = time.time()
    runner.FRESH = a.fresh
    book = Book(load_figs=not a.list)
    if a.list:
        for c in book.chapters:
            print(f'{"✓" if c["ready"] else "·"} {c["label"] or "—":<8} {c["id"]:<12} {c["short"]}')
        return 0
    bad = [i for i in a.ids if i != "index" and i not in book.by_id]
    if bad:
        sys.exit(f"没有这些章：{' '.join(bad)}（python3 tools/book/build.py --list 看全部 id）")
    if not a.one:
        write_whole(ROOT / "tools" / "exercises.json", json.dumps(book.exercises, ensure_ascii=False, indent=1) + "\n")
    want = a.ids or [c["id"] for c in book.chapters if c["ready"]] + (["index"] if (SRC / "ch" / "index.txt").exists() else [])
    failed = 0
    if a.one or len(want) <= 2:
        for cid in want:
            t1 = time.time()
            if cid == "index":
                c, pg = {"id": "index", "file": "index.html"}, book.build_index()
            else:
                c = book.by_id[cid]
                if not c["ready"]:
                    print(f"{cid}：还没有书稿 src/ch/{cid}.txt")
                    failed += 1
                    continue
                pg = book.build_chapter(c)
            failed += len(pg.errors)
            print(report(c, pg, time.time() - t1), flush=True)
        if a.one:
            return 1 if failed else 0
    else:
        # 汇总页（术语表、排错手册、卡片、首页）只依赖书稿，不依赖别章的构建结果；首页的统计数字例外，放到最后
        jobs, todo, running = max(1, a.j), [i for i in want if i != "index"], []
        base = [sys.executable, "-B", str(HERE / "build.py"), "--one"] + (["--fresh"] if a.fresh else [])
        while todo or running:
            while todo and len(running) < jobs:
                cid = todo.pop(0)
                log = tempfile.TemporaryFile("w+", encoding="utf-8")
                running.append((subprocess.Popen(base + [cid], stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, env=dict(os.environ)), log))
            for item in running[:]:
                p, log = item
                if p.poll() is not None:
                    running.remove(item)
                    log.seek(0)
                    print(log.read().rstrip(), flush=True)
                    failed += p.returncode != 0
            time.sleep(0.05)
        if "index" in want:
            pg = book.build_index()
            failed += len(pg.errors)
            print(report({"id": "index", "file": "index.html"}, pg, 0))
    failed += finish(book, whole=not a.ids)
    st = runner.STATS
    print(f'本进程运行命令 {st["run"]} 条（{st["secs"]:.1f}s），缓存命中 {st["hit"]}；总用时 {time.time() - t0:.1f}s；{"错误 " + str(failed) if failed else "没有错误"}')
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
