"""Build the HTML book.

    python3 tools/book/build.py            all pages
    python3 tools/book/build.py c05 index  only these pages
    python3 tools/book/build.py --fresh    ignore the command cache (re-run every tool)

Sources live in src/ (page text, figures, widgets); output is index.html and book/*.html.
Each page is one self-contained file: styles, scripts, figures and captured tool output are inline.
"""
from __future__ import annotations

import importlib
import json
import sys
import time
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import markup  # noqa: E402
import reg  # noqa: E402
import runner  # noqa: E402
from env import ROOT  # noqa: E402
from figlib import defs_svg  # noqa: E402

SRC = ROOT / "src"
OUT = ROOT / "book"
SERIES = "SystemVerilog × RV32 实验室"
LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="6" y="6" width="20" height="20" rx="4.5" fill="var(--accent-bg)" stroke="var(--accent)" stroke-width="1.8"/>'
        '<path d="M10 19 h3 v-6 h4 v6 h3 v-6 h2" fill="none" stroke="var(--accent)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M11 6V3M16 6V3M21 6V3M11 29v-3M16 29v-3M21 29v-3M6 11H3M6 16H3M6 21H3M29 11h-3M29 16h-3M29 21h-3" stroke="var(--seq)" stroke-width="1.8" stroke-linecap="round"/></svg>')
ICON_THEME = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.2 5.2l1.6 1.6M17.2 17.2l1.6 1.6M5.2 18.8l1.6-1.6M17.2 6.8l1.6-1.6"/></svg>'
ICON_MENU = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>'
EARLY_THEME = ("(function(){try{var t=localStorage.getItem('svlab.theme');if(!t&&window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches)t='dark';"
               "if(t)document.documentElement.setAttribute('data-theme',t);}catch(e){}})();")


class Book:
    def __init__(self):
        sys.path.insert(0, str(SRC))
        self.meta = importlib.import_module("book")
        for f in sorted((SRC / "figs").glob("*.py")):
            importlib.import_module(f"figs.{f.stem}")
        importlib.import_module("gens")
        self.figs, self.gens = reg.FIGS, reg.GENS
        self.parts = self.meta.PARTS
        self.chapters = self.meta.CHAPTERS
        self.by_id = {c["id"]: c for c in self.chapters}
        for c in self.chapters:
            c["file"] = f"{c['id'][1:] if c['id'][0] == 'c' else c['id']}-{c['slug']}.html"
            c["ready"] = (SRC / f"{c['id']}.txt").exists()
        self.css = (HERE / "theme.css").read_text(encoding="utf-8")
        self.js = (HERE / "app.js").read_text(encoding="utf-8")
        self.tools = self._tools()

    @staticmethod
    def _tools() -> list[dict]:
        import doctor
        return doctor.collect()

    def href(self, pg_or_ch, target_id: str) -> str:
        """Relative link from the page being rendered to another page."""
        here_is_index = pg_or_ch.get("id") == "index"
        if target_id == "index":
            return "index.html" if here_is_index else "../index.html"
        f = self.by_id[target_id]["file"]
        return f"book/{f}" if here_is_index else f

    def xref(self, pg, target: str, anchor: str, text: str | None) -> str:
        if target != "index" and target not in self.by_id:
            pg.errors.append(f"[[{target}]]：没有这一章")
            return f"<mark>?{target}</mark>"
        if target == "index":
            return f'<a href="{self.href(pg.ch, "index")}{anchor}">{text or "首页"}</a>'
        c = self.by_id[target]
        label = text or (f"第 {int(c['no'])} 章《{c['title']}》" if c["id"][0] == "c" else f"附录《{c['title']}》")
        return f'<a href="{self.href(pg.ch, target)}{anchor}">{label}</a>'

    # ── page pieces ──
    def sidebar(self, cur: dict, sections: list[tuple[str, str]]) -> str:
        o = []
        for part in self.parts:
            o.append(f'<h2><i>{part["no"]}</i>{escape(part["title"])}</h2>')
            for c in self.chapters:
                if c["part"] != part["id"]:
                    continue
                on = c["id"] == cur.get("id")
                num = c["no"] if c["id"][0] == "c" else c["id"].upper()
                if c["ready"]:
                    o.append(f'<a class="ch{" on" if on else ""}" data-ch="{c["id"]}" href="{self.href(cur, c["id"])}"><b>{num}</b><span>{escape(c["title"])}</span></a>')
                else:
                    o.append(f'<a class="ch" style="opacity:.45;pointer-events:none"><b>{num}</b><span>{escape(c["title"])}</span></a>')
                if on and sections:
                    o.append('<div class="secs">' + "".join(f'<a href="#{i}">{escape(t)}</a>' for i, t in sections) + "</div>")
        return "".join(o)

    def shell(self, cur: dict, title: str, crumb: str, body: str, widgets: set[str], extra_css: str = "") -> str:
        wjs = "".join((SRC / "widgets" / f"{w}.js").read_text(encoding="utf-8") + "\n" for w in sorted(widgets))
        if wjs:
            wjs = "window.SVLAB_WIDGETS = window.SVLAB_WIDGETS || {};\n" + wjs
        home = self.href(cur, "index")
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
<body>
{defs_svg()}
<header class="topbar">
<button type="button" class="iconbtn" id="menu-btn" aria-label="目录">{ICON_MENU}</button>
<a class="brand" href="{home}">{LOGO}<span>{SERIES}</span><small>开源 EDA 实战教程</small></a>
<span class="crumb">{crumb}</span><span class="spacer"></span>
<button type="button" class="iconbtn" id="theme-btn" aria-label="切换深浅色" title="切换深浅色">{ICON_THEME}</button>
</header>
<div class="readbar"></div>
<nav class="side" aria-label="教程目录">{self.sidebar(cur, getattr(self, "_sections", []))}</nav>
<main>
{body}
</main>
<script>
{wjs}{self.js}
</script>
</body>
</html>
"""

    def colophon(self) -> str:
        want = ["iverilog", "verilator", "yosys", "sby", "nextpnr-ice40", "nextpnr-ecp5"]
        vers = [f'{t["tool"]} {t["version"]}' for t in self.tools if t["tool"] in want and t.get("version")]
        return ('<footer class="colophon">本页的终端输出、波形和原理图都不是手绘的示意：它们由 <code>tools/book/build.py</code> 在构建时'
                '运行随课代码得到。重建一次页面，等于把全书实验重跑一遍。<br>构建所用工具：' + " · ".join(f"<code>{escape(v)}</code>" for v in vers)
                + f" · 构建日期 {time.strftime('%Y-%m-%d')}</footer>")

    def build_chapter(self, c: dict) -> markup.Page:
        pg = markup.Page(self, c)
        text = (SRC / f"{c['id']}.txt").read_text(encoding="utf-8")
        body = markup.render(text, pg)
        part = next(p for p in self.parts if p["id"] == c["part"])
        is_ch = c["id"][0] == "c"
        kick = f'<span class="no">第 {int(c["no"])} 章</span>' if is_ch else f'<span class="no">附录 {c["id"][1:]}</span>'
        chips = [f'<span class="chip">约 <b>{c["minutes"]}</b> 分钟</span>'] if c.get("minutes") else []
        if pg.stats["lab"]:
            chips.append(f'<span class="chip"><b>{pg.stats["lab"]}</b> 个实验</span>')
        if pg.fig_n:
            chips.append(f'<span class="chip"><b>{pg.fig_n}</b> 张图</span>')
        if pg.stats["run"]:
            chips.append(f'<span class="chip"><b>{pg.stats["run"]}</b> 段实测输出</span>')
        chips += [f'<span class="chip tool">{escape(t)}</span>' for t in c.get("tools", [])]
        goals = "".join(f"<li>{markup.inline(g, pg)}</li>" for g in c.get("goals", []))
        where = f'第{part["no"]}篇 · {escape(part["title"])}' if is_ch else "速查与排错"
        hero = (f'<header class="hero"><div class="kicker">{kick}<span>{where}</span></div>'
                f'<h1>{escape(c["title"])}</h1><p class="lead">{markup.inline(c["lead"], pg)}</p>'
                f'<div class="meta">{"".join(chips)}</div>' + (f'<ul class="goals">{goals}</ul>' if goals else "") + "</header>")
        ready = [x for x in self.chapters if x["ready"]]
        k = ready.index(c)
        prev = ready[k - 1] if k > 0 else None
        nxt = ready[k + 1] if k + 1 < len(ready) else None
        pager = '<nav class="pager">'
        pager += (f'<a href="{prev["file"]}"><small>← 上一章</small><b>{escape(prev["title"])}</b></a>' if prev
                  else '<a href="../index.html"><small>← 返回</small><b>教程首页</b></a>')
        pager += (f'<a class="next" href="{nxt["file"]}"><small>下一章 →</small><b>{escape(nxt["title"])}</b></a>' if nxt
                  else '<a class="next" href="../index.html"><small>回到 →</small><b>教程首页</b></a>')
        pager += "</nav>"
        done = (f'<button type="button" class="done-btn" data-id="{c["id"]}" aria-pressed="false">'
                '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'
                '<span>标记本章已完成</span></button>')
        self._sections = pg.sections
        crumb = (f'第{part["no"]}篇 {escape(part["title"])}' if is_ch else "附录") + f' / {escape(c["title"])}'
        html = self.shell(c, f'{c["title"]} · {SERIES}', crumb,
                          f'<article class="page">{hero}{body}{done}{pager}{self.colophon()}</article>', pg.widgets)
        OUT.mkdir(exist_ok=True)
        (OUT / c["file"]).write_text(html, encoding="utf-8")
        return pg

    def build_index(self) -> markup.Page:
        c = {"id": "index", "no": "", "dir": ".", "title": SERIES}
        pg = markup.Page(self, c)
        body = markup.render((SRC / "index.txt").read_text(encoding="utf-8"), pg)
        self._sections = pg.sections
        css = (SRC / "index.css").read_text(encoding="utf-8") if (SRC / "index.css").exists() else ""
        html = self.shell(c, f"{SERIES} · 用开源 EDA 从一根导线做到一颗处理器", "教程首页",
                          f'<article class="page home">{body}{self.colophon()}</article>', pg.widgets, css)
        (ROOT / "index.html").write_text(html, encoding="utf-8")
        return pg


def main(argv: list[str]) -> int:
    t0 = time.time()
    if "--fresh" in argv:
        runner.FRESH = True
    want = [a for a in argv if not a.startswith("--")]
    book = Book()
    failed = 0
    report = []
    targets = [c for c in book.chapters if c["ready"] and (not want or c["id"] in want)]
    for c in targets:
        t1 = time.time()
        pg = book.build_chapter(c)
        size = (OUT / c["file"]).stat().st_size
        s = pg.stats
        print(f'{c["id"]} {c["file"]:<28} {size / 1024:7.0f} KB  图 {pg.fig_n:<3} 实验 {s["lab"]:<2} 实测 {s["run"]:<3} 代码 {s["code"]:<3} '
              f'自测 {s["quiz"]:<2} 练习 {s["ex"]:<2} {time.time() - t1:5.1f}s')
        for e in pg.errors:
            failed += 1
            print("  ERROR " + e.replace("\n", "\n        "))
        report.append({"id": c["id"], "file": c["file"], "bytes": size, "figures": pg.fig_n, **s, "errors": pg.errors})
    if (not want or "index" in want) and (SRC / "index.txt").exists():
        pg = book.build_index()
        print(f'index index.html {(ROOT / "index.html").stat().st_size / 1024:7.0f} KB  图 {pg.fig_n}')
        for e in pg.errors:
            failed += 1
            print("  ERROR " + e.replace("\n", "\n        "))
    (ROOT / "build").mkdir(exist_ok=True)
    (ROOT / "build" / "report.json").write_text(json.dumps({"pages": report, "commands": runner.LOG}, ensure_ascii=False, indent=1), encoding="utf-8")
    st = runner.STATS
    print(f'命令：新运行 {st["run"]}（{st["secs"]:.1f}s），缓存命中 {st["hit"]}；总用时 {time.time() - t0:.1f}s；错误 {failed}')
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
