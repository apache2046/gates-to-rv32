"""KiCad 的文件都是 s 表达式：一层层的括号，每个括号里第一个词是名字。这里读进来，写出去。

读进来是嵌套的 Python 列表。没有引号的词是 Atom（一种 str），带引号的是普通的 str：
    loads('(at 1.5 2 "R1")')   ->   [Atom('at'), Atom('1.5'), Atom('2'), 'R1']
写出去时数字最多 6 位小数、不留末尾的 0，True 和 False 写成 yes 和 no，和 KiCad 自己写的一样。
"""
from __future__ import annotations

import re


class Atom(str):
    """没有引号的词。"""
    __slots__ = ()


TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')      # 带引号的 | 括号 | 裸词
ESCAPE = {"n": "\n", "t": "\t", "r": "\r"}


def loads(text: str) -> list:
    """一个文件里只有一个最外层的括号，返回它。"""
    top: list = []
    outer: list = []                                               # 还没有合上的括号
    cur = top
    for m in TOKEN.finditer(text):
        if m[2] == "(":
            outer.append(cur)
            cur.append([])
            cur = cur[-1]
        elif m[2] == ")":
            cur = outer.pop()
        elif m[3] is not None:
            cur.append(Atom(m[3]))
        else:
            cur.append(re.sub(r"\\(.)", lambda e: ESCAPE.get(e[1], e[1]), m[1]))
    if outer:
        raise ValueError("括号没有配对")
    return top[0]


def _number(x: float) -> str:
    t = f"{x:.6f}".rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t


def _word(x) -> str:
    if isinstance(x, Atom):
        return str(x)
    if isinstance(x, bool):                                        # bool 也是 int，要先问
        return "yes" if x else "no"
    if isinstance(x, (int, float)):
        return _number(x)
    t = str(x).replace("\\", "\\\\").replace('"', '\\"')
    return '"' + t.replace("\n", "\\n").replace("\t", "\\t") + '"'


def dumps(node: list, depth: int = 0) -> str:
    """名字和简单的值写在一行，每个子括号另起一行，用制表符缩进。"""
    pad = "\t" * depth
    line = pad + "(" + " ".join(_word(x) for x in node if not isinstance(x, list))
    subs = [x for x in node if isinstance(x, list)]
    if not subs:
        return line + ")"
    if all(s and s[0] == "xy" for s in subs):                      # 一串坐标排在一行里
        body = pad + "\t" + " ".join(dumps(s) for s in subs)
    else:
        body = "\n".join(dumps(s, depth + 1) for s in subs)
    return f"{line}\n{body}\n{pad})"


def S(name: str, *rest) -> list:
    """写起来省事的构造：S("at", 1, 2, 90) 就是 (at 1 2 90)。"""
    return [Atom(name), *rest]


# ---- 在读进来的列表里找东西 --------------------------------------------------------------
def kids(node: list, name: str) -> list[list]:
    """所有叫 name 的子括号。"""
    return [x for x in node if isinstance(x, list) and x and x[0] == name]


def kid(node: list, name: str, default=None):
    """第一个叫 name 的子括号。"""
    return next(iter(kids(node, name)), default)


def val(node: list, name: str, default: str = "") -> str:
    """(name value …) 里的 value。"""
    k = kid(node, name)
    return k[1] if k and len(k) > 1 else default


def prop(node: list, name: str, default: str = "") -> str:
    """(property "name" "value" …) 里的 value。"""
    return next((p[2] for p in kids(node, "property") if p[1] == name), default)
