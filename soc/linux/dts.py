#!/usr/bin/env python3
"""把设备树的文本（.dts）编译成内核认得的二进制（.dtb），也能反过来打印。标准的工具叫 dtc，这里只实现用得到的部分。

    python3 -B dts.py soc.dts -o build/soc.dtb       编译
    python3 -B dts.py soc.dts --set '/cpus:timebase-frequency=<20000000>' -o build/x.dtb
                                                      先改一个属性再编译（可以给几次；--drop 路径 去掉一个节点或属性）
    python3 -B dts.py soc.dts --initrd build/extra.cpio@0x80390000 -o build/x.dtb
                                                      告诉内核：这个地址上另有一包文件，启动时展开到根文件系统里
    python3 -B dts.py --print build/soc.dtb           把任何一份 .dtb 打印成文本

认得的写法：/dts-v1/、/memreserve/ 起点 大小、节点、标号、属性（"字符串"、<数 &标号>、[十六进制字节]，逗号分开可以并列）、两种注释。
不认得的：#include、/include/、宏、表达式、/bits/、用 &标号 { … } 补写节点。
.dtb 的格式见 Devicetree Specification 第 5 章：文件头、内存保留表、结构块（一串 32 位记号）、字符串块（属性的名字）。数都是大端。
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
from pathlib import Path

MAGIC, BEGIN, END_NODE, PROP, NOP, END = 0xD00DFEED, 1, 2, 3, 4, 9
TOKEN = re.compile(r"""\s+ | //[^\n]* | /\*.*?\*/
    | (?P<dir>/dts-v1/|/memreserve/) | (?P<str>"(?:\\.|[^"\\])*") | (?P<label>[A-Za-z_]\w*):(?=\s*[A-Za-z/&])
    | (?P<ref>&\w+) | (?P<punct>[{}();=<>\[\],]) | (?P<name>/(?=\s*\{)|[\w,.+?#@-]+)""", re.X | re.S)


ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)")


def unescape(m: re.Match) -> str:
    """字符串里的 \\0、\\n、\\x41 这些写法，和 C 语言相同"""
    s = m[1]
    if s[0] == "x" and len(s) > 1:
        return chr(int(s[1:], 16))
    return chr(int(s, 8)) if s[0] in "01234567" else {"n": "\n", "t": "\t", "r": "\r"}.get(s, s)


class Error(Exception):
    pass


class Node:
    def __init__(self, name: str):
        self.name, self.label = name, ""
        self.props: dict[str, list] = {}         # 名字 → 几段值；引用还没有换成编号的时候是 ("ref", 标号)
        self.children: list[Node] = []

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

    def find(self, path: str) -> "Node":
        node = self
        for part in path.strip("/").split("/"):
            if part:
                hits = [c for c in node.children if part in (c.name, c.name.split("@")[0])]
                if len(hits) != 1:
                    raise Error(f"找不到节点 {path}（卡在 {part}）")
                node = hits[0]
        return node


# ───────────────────────── 文本 → 树 ─────────────────────────
class Parser:
    def __init__(self, text: str, name: str = ""):
        self.toks: list[tuple[str, str, int]] = []
        at, line = 0, 1
        while at < len(text):
            m = TOKEN.match(text, at)
            if not m:
                raise Error(f"{name}:{line}：看不懂 {text[at:at + 20].splitlines()[0]!r}")
            if m.lastgroup:
                self.toks.append((m.lastgroup, m[m.lastgroup], line))
            line += m[0].count("\n")
            at = m.end()
        self.name, self.i = name, 0

    def fail(self, want: str):
        kind, text, line = self.toks[min(self.i, len(self.toks) - 1)]
        raise Error(f"{self.name}:{line}：这里应当是{want}，看到的却是 {text!r}")

    def peek(self) -> str:
        return self.toks[self.i][1] if self.i < len(self.toks) else ""

    def take(self, want: str = "") -> str:
        if self.i >= len(self.toks) or (want and self.toks[self.i][1] != want):
            self.fail(f" {want}")
        self.i += 1
        return self.toks[self.i - 1][1]

    def kind(self) -> str:
        return self.toks[self.i][0] if self.i < len(self.toks) else ""

    def number(self) -> int:
        try:
            v = int(self.peek(), 0)
        except ValueError:
            self.fail("一个数")
        self.i += 1
        return v

    def file(self) -> tuple[Node, list[tuple[int, int]]]:
        reserve = []
        self.take("/dts-v1/")
        self.take(";")
        while self.peek() == "/memreserve/":
            self.take()
            reserve.append((self.number(), self.number()))
            self.take(";")
        if self.peek() != "/":
            self.fail("根节点 /")
        self.take()
        root = self.body(Node(""))
        if self.i != len(self.toks):
            self.fail("文件的结尾")
        return root, reserve

    def body(self, node: Node) -> Node:
        self.take("{")
        while self.peek() != "}":
            label = self.take() if self.kind() == "label" else ""
            if self.kind() != "name":
                self.fail("节点或属性的名字")
            name = self.take()
            if self.peek() == "{":
                child = self.body(Node(name))
                child.label = label
                if name in [c.name for c in node.children]:
                    raise Error(f"{self.name}：同一层里有两个 {name}")
                node.children.append(child)
            else:
                node.props[name] = self.value() if self.peek() == "=" else []
                self.take(";")
        self.take("}")
        self.take(";")
        return node

    def value(self) -> list:
        self.take("=")
        out = []
        while True:
            if self.kind() == "str":
                out.append(ESCAPE.sub(unescape, self.take()[1:-1]).encode("latin-1") + b"\0")
            elif self.peek() == "<":
                self.take()
                while self.peek() != ">":
                    out.append(("ref", self.take()[1:]) if self.kind() == "ref" else struct.pack(">I", self.number() & 0xFFFFFFFF))
                self.take()
            elif self.peek() == "[":
                self.take()
                digits = ""
                while self.peek() != "]":
                    digits += self.take()
                self.take()
                out.append(bytes.fromhex(digits))
            else:
                self.fail("一个值")
            if self.peek() != ",":
                return out
            self.take()


def resolve(root: Node) -> None:
    """被引用的节点得到一个编号（属性 phandle），引用换成这个编号"""
    labels = {n.label: n for n in root.walk() if n.label}
    used: dict[str, int] = {}
    for n in root.walk():
        for name, parts in n.props.items():
            for k, p in enumerate(parts):
                if isinstance(p, tuple):
                    if p[1] not in labels:
                        raise Error(f"节点 {n.name} 的 {name} 引用了 &{p[1]}，可是没有这个标号")
                    parts[k] = struct.pack(">I", used.setdefault(p[1], len(used) + 1))
    for label, number in used.items():
        labels[label].props["phandle"] = [struct.pack(">I", number)]


# ───────────────────────── 树 → .dtb ─────────────────────────
def flatten(root: Node, reserve: list[tuple[int, int]]) -> bytes:
    names = b""
    struct_block = bytearray()

    def pad(data: bytes) -> bytes:
        return data + bytes(-len(data) % 4)

    def emit(node: Node) -> None:
        nonlocal names
        struct_block.extend(struct.pack(">I", BEGIN) + pad(node.name.encode() + b"\0"))
        for name, parts in node.props.items():
            data, key = b"".join(parts), name.encode() + b"\0"
            at = names.find(key)                 # 同名的属性共用一份名字；正好是别的名字的结尾也行，dtc 就是这样做的
            if at < 0:
                at, names = len(names), names + key
            struct_block.extend(struct.pack(">III", PROP, len(data), at) + pad(data))
        for child in node.children:
            emit(child)
        struct_block.extend(struct.pack(">I", END_NODE))
    emit(root)
    struct_block.extend(struct.pack(">I", END))
    table = b"".join(struct.pack(">QQ", a, n) for a, n in [*reserve, (0, 0)])
    at_struct = 40 + len(table)
    at_names = at_struct + len(struct_block)
    return struct.pack(">10I", MAGIC, at_names + len(names), at_struct, at_names, 40, 17, 16, 0, len(names), len(struct_block)) + table + struct_block + names


# ───────────────────────── .dtb → 文本 ─────────────────────────
def show(data: bytes) -> str:
    magic, _, at, at_names, at_table = struct.unpack(">5I", data[:20])
    if magic != MAGIC:
        raise Error("不是设备树：开头应当是 d00dfeed")
    out, depth = ["/dts-v1/;", ""], 0
    for k in range(at_table, at, 16):
        a, n = struct.unpack_from(">QQ", data, k)
        if n:
            out.append(f"/memreserve/ {a:#x} {n:#x};")

    def text(v: bytes) -> str:
        parts = v[:-1].split(b"\0")
        if v.endswith(b"\0") and all(p and all(32 <= c < 127 for c in p) for p in parts):
            return " = " + ", ".join(f'"{p.decode()}"' for p in parts)
        if v and len(v) % 4 == 0:
            return " = <" + " ".join(f"{x:#x}" for x in struct.unpack(f">{len(v) // 4}I", v)) + ">"
        return f" = [{v.hex(' ')}]" if v else ""
    while True:
        tok, = struct.unpack_from(">I", data, at)
        at += 4
        if tok == BEGIN:
            end = data.index(b"\0", at)
            out.append("    " * depth + (data[at:end].decode() or "/") + " {")
            at, depth = end + 4 & ~3, depth + 1          # 名字后面补到 4 的倍数
        elif tok == PROP:
            size, name = struct.unpack_from(">II", data, at)
            key = data[at_names + name:data.index(b"\0", at_names + name)].decode()
            out.append("    " * depth + key + text(data[at + 8:at + 8 + size]) + ";")
            at += 8 + (size + 3 & ~3)
        elif tok == END_NODE:
            depth -= 1
            out.append("    " * depth + "};")
        elif tok == END:
            return "\n".join(out)
        elif tok != NOP:
            raise Error(f"结构块里有不认识的记号 {tok}")


def build(text: str, name: str = "", sets: list[str] | None = None, drops: list[str] | None = None) -> bytes:
    """文本 → .dtb 的内容。sets："路径:属性=值"；drops："路径" 或 "路径:属性" """
    root, reserve = Parser(text, name).file()
    for item in sets or []:
        path, _, rest = item.partition(":")
        prop, eq, value = rest.partition("=")
        node = root.find(path)
        node.props[prop.strip()] = Parser("=" + value, "--set").value() if eq else []
    for item in drops or []:
        path, _, prop = item.partition(":")
        if prop:
            if root.find(path).props.pop(prop, None) is None:
                raise Error(f"{path} 没有属性 {prop}")
        else:
            gone = root.find(path)
            root.find(path.rstrip("/").rpartition("/")[0]).children.remove(gone)
    resolve(root)
    return flatten(root, reserve)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("-o", dest="out")
    ap.add_argument("--set", action="append")
    ap.add_argument("--drop", action="append")
    ap.add_argument("--initrd")
    ap.add_argument("--print", action="store_true", dest="show")
    a = ap.parse_args()
    try:
        if a.show:
            print(show(Path(a.file).read_bytes()))
            return 0
        if a.initrd:
            pack, _, at = a.initrd.rpartition("@")
            start, end = int(at, 0), int(at, 0) + Path(pack).stat().st_size
            a.set = [*(a.set or []), f"/chosen:linux,initrd-start=<{start:#x}>", f"/chosen:linux,initrd-end=<{end:#x}>"]
        blob = build(Path(a.file).read_text(encoding="utf-8"), Path(a.file).name, a.set, a.drop)
    except Error as e:
        print(f"dts.py：{e}", file=sys.stderr)
        return 1
    if a.out:
        Path(a.out).write_bytes(blob)
        print(f"{a.file} → {a.out}：{len(blob)} 字节")
    else:
        print(show(blob))
    return 0


if __name__ == "__main__":
    sys.exit(main())
