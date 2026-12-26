"""写 @gen 生成器时常用的几样东西。

    from genlib import gen, run, need, table, chart_figure, data_block
    import chart

    @gen("adder_depth")
    def adder_depth(pg, pos, kw, cap):
        d = need(run("make -s depth-ripple N=32", "labs/adders"), r"length=(\\d+)")      # 运行（有缓存），取出第一个括号
        ...
        return chart_figure(pg, [chart.line_chart(...)], cap, ["位数", "级数"], rows, ident="adder_depth")

生成器的名字全书唯一，用章的 id 打头（adders_depth、bpred_miss …）。
"""
from __future__ import annotations

import importlib
import json
import re
import sys
import threading
from html import escape
from pathlib import Path

import markup
import runner
from reg import gen, fig  # noqa: F401 - 供生成器文件直接 import

__all__ = ["gen", "fig", "run", "need", "table", "chart_figure", "data_block", "code", "escape", "lab_module"]


class GenError(RuntimeError):
    """生成器里抛出它，构建日志会写清是哪条命令、输出是什么。"""


_LABS, _LAB_LOCK = {}, threading.RLock()


def lab_module(rel: str):
    """把随课目录里的一个 Python 文件（比如 asic/spice/plots.py）当模块读进来。

    好几个目录里都有 plots.py、common.py，全书又在同一个进程里生成：直接 import，后来的会拿到先来的那一份。
    所以按完整路径记账；读的时候先把别的目录的模块藏起来，读完再把这一次读进来的短名字拿走。"""
    path = (runner.ROOT / rel).resolve()

    def ours(m) -> bool:                                          # 随课目录里的模块；tools/ 和 src/ 里的不算
        f = getattr(m, "__file__", None)
        return bool(f) and runner.ROOT in Path(f).resolve().parents and Path(f).resolve().relative_to(runner.ROOT).parts[0] not in ("tools", "src", ".tools")
    with _LAB_LOCK:
        if path not in _LABS:
            hidden = {n: m for n, m in list(sys.modules.items()) if ours(m)}
            for n in hidden:
                del sys.modules[n]
            old = list(sys.path)
            sys.path.insert(0, str(path.parent))
            try:
                _LABS[path] = importlib.import_module(path.stem)
            finally:
                sys.path[:] = old
                for n in [n for n, m in list(sys.modules.items()) if ours(m)]:
                    del sys.modules[n]
                sys.modules.update(hidden)
        return _LABS[path]


def run(cmd: str, cwd: str, ok: int | None = 0, deps: list[str] | None = None, save: list[str] | None = None, timeout: int = 3600) -> runner.Result:
    """运行一条命令（和 @run 共用缓存）。ok=None 表示不检查退出码。"""
    res = runner.run(cmd, cwd, deps=deps, save=save, timeout=timeout)
    if ok is not None and res.rc != ok:
        raise GenError(f"`{cmd}`（{cwd}）返回 {res.rc}\n{res.out[-1200:]}")
    return res


def need(res: runner.Result | str, rx: str, cast=float, group: int = 1, flags=re.M):
    """从输出里取一个数；取不到就报错（而不是悄悄画出一个 0）。"""
    text = res if isinstance(res, str) else res.out
    m = re.search(rx, text, flags)
    if not m:
        raise GenError(f"输出里没有 {rx!r}\n{text[-800:]}")
    return cast(m.group(group).replace(",", "")) if cast else m.group(group)


def table(head: list[str], rows: list[list[str]], align: str = "", cls: str = "") -> str:
    """HTML 表格。单元格是现成的 HTML；align 每列一个字符：r 右对齐，c 居中，其余左对齐。"""
    def cells(tag, row):
        return "".join(f'<{tag}{" class=" + chr(34) + align[k] + chr(34) if k < len(align) and align[k] in "rc" else ""}>{c}</{tag}>' for k, c in enumerate(row))
    h = "<thead><tr>" + cells("th", head) + "</tr></thead>" if any(head) else ""
    return f'<div class="tbl {cls}"><table>{h}<tbody>' + "".join("<tr>" + cells("td", r) + "</tr>" for r in rows) + "</tbody></table></div>"


def chart_figure(pg, charts: list[str], cap: str, head: list[str], rows: list[list[str]], ident: str | None = None, align: str | None = None,
                 src: str = "实测数据") -> str:
    """一张或几张数据图合成一个编号的图，后面跟一个可以展开的数据表。"""
    fig_html = markup.figure(pg, "".join(charts), cap, cls="chart", ident=ident, src=src, zoom=False)
    return fig_html + ('<details class="datatable"><summary>这张图的数据表</summary>'
                       + table(head, rows, align if align is not None else "." + "r" * (len(head) - 1)) + "</details>")


def data_block(ident: str, obj) -> str:
    """把数据嵌进页面给部件用：JSON.parse(document.getElementById(ident).textContent)"""
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/json" id="{ident}">{text}</script>'


def code(s: str) -> str:
    return f"<code>{escape(s)}</code>"
