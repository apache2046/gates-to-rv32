"""自动汇总的几页：术语表、排错手册、复习卡片、首页目录。内容来自各章的 ::: terms / pits / cards 和登记表。"""
from __future__ import annotations

import json
from html import escape

import markup
from genlib import data_block, gen


class _Sub:
    """渲染汇总条目时用的“替身页”：链接按当前页算，错误记到当前页。"""


def _inl(pg, text: str, ch: str = "") -> str:
    """ch：这段话原来在哪一章。那里写的 [[#锚点|…]] 指的是那一章的锚点"""
    return markup.inline(text.replace("[[#", f"[[{ch}#") if ch else text, pg)


@gen("all_terms")
def all_terms(pg, pos, kw, cap):
    """术语表：按英文首字母分组，带一个筛选框。"""
    terms = sorted(pg.book.terms.values(), key=lambda t: (markup.plain(t["en"]).lower().lstrip("0123456789"), t["id"]))
    groups: dict[str, list] = {}
    for t in terms:
        c = markup.plain(t["en"])[:1].upper()
        groups.setdefault(c if "A" <= c <= "Z" else "#", []).append(t)
    out = ['<div class="filter"><input type="text" id="termfind" placeholder="输入中文或英文，马上筛选" autocomplete="off" spellcheck="false">'
           f'<span>共 {len(terms)} 条</span></div>']
    out.append('<p class="letters">' + " ".join(f'<a href="#L{k}">{k}</a>' for k in groups) + "</p>")
    for k, ts in groups.items():
        rows = "".join(
            f'<tr id="t-{t["id"]}"><td><b>{_inl(pg, t["en"])}</b></td><td>{_inl(pg, t["zh"])}</td><td>{_inl(pg, t["def"], t["ch"])}</td>'
            f'<td>{pg.book.xref(pg, t["ch"], "", pg.book.by_id[t["ch"]]["label"])}</td></tr>' for t in ts)
        out.append(f'<h3 id="L{k}">{k}</h3><div class="tbl terms-all"><table><thead><tr><th>英文</th><th>中文</th><th>一句话</th><th>在哪讲</th></tr></thead><tbody>{rows}</tbody></table></div>')
    out.append('<p class="none" id="termnone" style="display:none">没有这个词。换个说法，或者按 <kbd>/</kbd> 搜全书。</p>')
    out.append("""<script>(function(){var i=document.getElementById('termfind');function f(){var q=i.value.trim().toLowerCase(),all=0;
document.querySelectorAll('.terms-all').forEach(function(t){var n=0;t.querySelectorAll('tbody tr').forEach(function(r){var ok=!q||r.textContent.toLowerCase().indexOf(q)>=0;r.style.display=ok?'':'none';n+=ok;});
t.style.display=n?'':'none';t.previousElementSibling.style.display=n?'':'none';all+=n;});document.getElementById('termnone').style.display=all?'none':'';}i.addEventListener('input',f);})();</script>""")
    return "\n".join(out)


@gen("all_pits")
def all_pits(pg, pos, kw, cap):
    """排错手册的主体：按篇分组，每条注明出自哪一章。"""
    by_part: dict[str, list] = {}
    for p in pg.book.pits:
        by_part.setdefault(pg.book.by_id[p["ch"]]["part"], []).append(p)
    out = ['<div class="filter"><input type="text" id="pitfind" placeholder="粘贴报错里的几个词，或者描述现象" autocomplete="off" spellcheck="false">'
           f'<span>共 {len(pg.book.pits)} 条</span></div>']
    for part in pg.book.parts:
        ps = by_part.get(part["id"])
        if not ps:
            continue
        pg.sections.append((f"pit-{part['id']}", part["title"], 2))
        rows = "".join(f'<tr><td>{_inl(pg, p["see"], p["ch"])}</td><td>{_inl(pg, p["why"], p["ch"])}</td><td>{_inl(pg, p["do"], p["ch"])}</td>'
                       f'<td>{pg.book.xref(pg, p["ch"], "#pits", pg.book.by_id[p["ch"]]["label"])}</td></tr>' for p in ps)
        out.append(f'<h3 id="pit-{part["id"]}">{"" if part["no"] in ("", "附") else "第" + part["no"] + "篇　"}{escape(part["title"])}</h3><div class="tbl pits-all"><table><thead><tr><th>看到什么</th><th>多半是因为</th>'
                   f'<th>怎么办</th><th>出处</th></tr></thead><tbody>{rows}</tbody></table></div>')
    out.append('<p class="none" id="pitnone" style="display:none">没有哪一条同时含有这几个词。去掉文件名、行号和信号名，只留两三个词；还没有，就按 <kbd>/</kbd> 搜全书。</p>')
    out.append("""<script>(function(){var i=document.getElementById('pitfind');function f(){var w=i.value.trim().toLowerCase().split(/\\s+/).filter(Boolean),all=0;
document.querySelectorAll('.pits-all').forEach(function(t){var n=0;t.querySelectorAll('tbody tr').forEach(function(r){var s=r.textContent.toLowerCase(),ok=w.every(function(x){return s.indexOf(x)>=0;});r.style.display=ok?'':'none';n+=ok;});
t.style.display=n?'':'none';t.previousElementSibling.style.display=n?'':'none';all+=n;});document.getElementById('pitnone').style.display=all?'none':'';}i.addEventListener('input',f);})();</script>""")
    return "\n".join(out)


@gen("all_cards")
def all_cards(pg, pos, kw, cap):
    """把全书的卡片交给 deck 部件：每张带上出处。"""
    part_of = {c["id"]: c["part"] for c in pg.book.chapters}
    title = {p["id"]: f"第{p['no']}篇 {p['title']}" if p["no"] != "附" else p["title"] for p in pg.book.parts if p.get("no")}
    data = [{"q": _inl(pg, c["q"], c["ch"]), "a": _inl(pg, c["a"], c["ch"]), "c": c["ch"], "l": pg.book.by_id[c["ch"]]["label"], "t": pg.book.by_id[c["ch"]]["short"],
             "h": pg.book.href(pg.ch["id"], c["ch"]), "p": part_of[c["ch"]], "k": c["ch"] + ":" + markup.plain(c["q"])[:40]} for c in pg.book.cards]
    used = [p for p in title if any(d["p"] == p for d in data)]
    pg.widgets.add("deck")
    args = escape(json.dumps({"data": "deck-data"}))
    return data_block("deck-data", {"cards": data, "parts": [[p, title[p]] for p in used]}) + f'<div class="widget" data-w="deck" data-args="{args}"><div class="w-body"></div></div>'


@gen("toc")
def toc(pg, pos, kw, cap):
    """首页的目录：每篇一块，每章一行。"""
    book, out = pg.book, []
    for part in book.parts:
        chs = [c for c in book.chapters if c["part"] == part["id"]]
        if not chs or part["id"] == "tools":
            continue
        rows = []
        for c in chs:
            href = f' href="{book.href("index", c["id"])}"' if c["ready"] else ""
            hours = f'{c["minutes"] / 60:.1f} 小时'.replace(".0 ", " ") if c.get("minutes") else ""
            rows.append(f'<a class="row{"" if c["ready"] else " off"}{" proj" if c["kind"] == "project" else ""}" data-ch="{c["id"]}"{href}><b>{c["no"]}</b>'
                        f'<span class="t">{escape(c["title"])}</span><small>{hours}</small></a>')
        head = f'<i>{part["no"]}</i>' if part.get("no") else ""
        out.append(f'<section class="tocpart" id="part-{part["id"]}"><header>{head}<div><h3>{escape(part["title"])}</h3><p>{escape(part["desc"])}</p></div></header>'
                   f'<div class="rows">{"".join(rows)}</div></section>')
    return "\n".join(out)
