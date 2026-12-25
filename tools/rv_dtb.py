#!/usr/bin/env python3
"""rv_dtb —— 设备树：告诉操作系统这台计算机里有什么、在什么地址。

Linux 不会自己去找硬件。它启动时，寄存器 a1 指向一份二进制的“设备树”（.dtb）：一棵由节点和属性组成的树，
写着内存多大、串口在哪、定时器多快。通常用 dtc 把文本编译成这种格式；格式很简单，这里直接写出来，不需要别的工具。

    python3 tools/rv_dtb.py -o platform.dtb                     大地图的设备树
        --ram 64M  --timebase 10000000  --isa rv32ima  --bootargs "…"
        --no-plic                                                 串口不接中断（内核改用定时轮询）
    python3 tools/rv_dtb.py --print platform.dtb                把任何一份 .dtb 打印成文本

格式（Devicetree Specification 第 5 章）：文件头 40 字节；内存保留表；结构块，是一串 32 位的记号；字符串块，放属性的名字。
所有的数都是大端。
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

MAGIC, BEGIN_NODE, END_NODE, PROP, NOP, END = 0xD00DFEED, 1, 2, 3, 4, 9


class Node:
    """一个节点：名字、属性（字符串、整数列表、字符串列表，或 True 表示只要名字）、子节点。"""

    def __init__(self, name: str, *children: "Node", **props):
        self.name, self.children = name, list(children)
        # Python 的参数名里不能有 , 和 -：riscv__isa → riscv,isa，mmu_type → mmu-type。只有 device_type 真的带下划线
        self.props = {k if k == "device_type" else k.replace("__", ",").replace("_", "-"): v for k,
                      v in props.items()}

    def set(self, name: str, value) -> "Node":          # 名字里有 # 这类字符的属性
        self.props[name] = value
        return self


def encode(value) -> bytes:
    if value is True:
        return b""
    if isinstance(value, bytes):                         # 从别的 .dtb 里读来的，原样写回
        return value
    if isinstance(value, str):
        return value.encode() + b"\0"
    if isinstance(value, int):
        value = [value]
    return b"".join(v.encode() + b"\0" if isinstance(v, str) else struct.pack(">I", v)
                    for v in value)


def flatten(root: Node) -> bytes:
    """整棵树 → .dtb 的内容。"""
    names, struct_block = b"", b""

    def pad(data: bytes) -> bytes:                       # 每样东西都从 4 的倍数开始
        return data + bytes(-len(data) % 4)

    def walk(node: Node) -> None:
        nonlocal names, struct_block
        struct_block += struct.pack(">I", BEGIN_NODE) + pad(node.name.encode() + b"\0")
        for name, value in node.props.items():
            key, data = name.encode() + b"\0", encode(value)
            # 同名的属性共用一份名字
            at = names.find(b"\0" + key) + 1 if not names.startswith(key) else 0
            if at == 0 and not names.startswith(key):
                at = len(names)
                names += key
            struct_block += struct.pack(">III", PROP, len(data), at) + pad(data)
        for child in node.children:
            walk(child)
        struct_block += struct.pack(">I", END_NODE)

    walk(root)
    struct_block += struct.pack(">I", END)
    head, reserved = 40, bytes(16)                       # 内存保留表是空的，只有结尾的一项全 0
    at_struct, at_names = head + len(reserved), head + len(reserved) + len(struct_block)
    total = at_names + len(names)
    header = struct.pack(">10I", MAGIC, total, at_struct, at_names, head, 17, 16, 0, len(names),
                         len(struct_block))
    return header + reserved + struct_block + names


def parse(data: bytes) -> Node:
    """.dtb 的内容 → 树；属性的值原样留作字节。"""
    magic, _, at, at_names, _, version, *_ = struct.unpack(">10I", data[:40])
    if magic != MAGIC or version < 16:
        raise ValueError("不是设备树")
    stack = [Node("")]
    while True:
        token, = struct.unpack_from(">I", data, at)
        at += 4
        if token == BEGIN_NODE:
            end = data.index(b"\0", at)
            node = Node(data[at:end].decode())
            stack[-1].children.append(node)
            stack.append(node)
            at = end + 4 - (end - at) % 4 if (end + 1 - at) % 4 else end + 1
        elif token == PROP:
            size, name = struct.unpack_from(">II", data, at)
            start = at_names + name
            key = data[start:data.index(b"\0", start)].decode()
            stack[-1].props[key] = data[at + 8:at + 8 + size]
            at += 8 + (size + 3) // 4 * 4
        elif token == END_NODE:
            stack.pop()
        elif token == END:
            return stack[0].children[0]
        elif token != NOP:
            raise ValueError(f"结构块里有不认识的记号 {token}")


def show(node: Node, depth: int = 0) -> str:
    """打印成 .dts 的样子。"""
    pad, text = "    " * depth, []

    def value(v) -> str:
        data = v if isinstance(v, bytes) else encode(v)
        parts = data[:-1].split(b"\0") if data.endswith(b"\0") else []
        if data and all(p and all(32 <= c < 127 for c in p) for p in parts) and parts:
            return " = " + ", ".join(f'"{p.decode()}"' for p in parts)
        if len(data) % 4 == 0 and data:
            return " = <" + " ".join(f"{x:#x}"
                                     for x in struct.unpack(f">{len(data) // 4}I", data)) + ">"
        return f" = [{data.hex(' ')}]" if data else ""

    text.append(f"{pad}{node.name or '/'} {{")
    text += [f"{pad}    {name}{value(v)};" for name, v in node.props.items()]
    text += [show(c, depth + 1) for c in node.children]
    return "\n".join(text + [f"{pad}}};"])


def platform(ram: int = 64 << 20, timebase: int = 10_000_000, isa: str = "rv32ima",
             bootargs: str = "", plic: bool = True) -> Node:
    """课程的大地图。地址和 iss/ 的 Config::platform() 相同。"""
    cpu_irq, plic_id, syscon = 1, 2, 3                   # 别的节点用这些号来指它们（phandle）
    serial = Node("serial@10000000", compatible="ns16550a", reg=[0, 0x1000_0000, 0, 0x100],
                  clock_frequency=3_686_400)
    soc = Node("soc",
               Node("test@100000", compatible=["sifive,test1", "sifive,test0", "syscon"],
                    reg=[0, 0x10_0000, 0, 0x1000], phandle=syscon),
               Node("clint@2000000", compatible=["sifive,clint0", "riscv,clint0"],
                    reg=[0, 0x200_0000, 0, 0x1_0000],
                    interrupts_extended=[cpu_irq, 3, cpu_irq, 7]),
               serial, compatible="simple-bus", ranges=True)
    soc.set("#address-cells", 2).set("#size-cells", 2)
    if plic:
        serial.props.update({"interrupt-parent": plic_id, "interrupts": 10})
        node = Node("plic@c000000", compatible=["sifive,plic-1.0.0", "riscv,plic0"],
                    reg=[0, 0xC00_0000, 0, 0x40_0000], interrupts_extended=[cpu_irq, 11],
                    riscv__ndev=31, interrupt_controller=True, phandle=plic_id)
        soc.children.insert(2, node.set("#interrupt-cells", 1).set("#address-cells", 0))
    controller = Node("interrupt-controller", compatible="riscv,cpu-intc",
                      interrupt_controller=True, phandle=cpu_irq).set("#interrupt-cells", 1)
    cpu = Node("cpu@0", controller, device_type="cpu", reg=0, status="okay", compatible="riscv",
               riscv__isa=isa, mmu_type="riscv,none")
    cpus = Node("cpus", cpu, timebase_frequency=timebase)
    cpus.set("#address-cells", 1).set("#size-cells", 0)
    return Node("",
                Node("chosen",
                     bootargs=bootargs or "earlycon=uart8250,mmio,0x10000000 console=ttyS0",
                     stdout_path="/soc/serial@10000000"),
                Node("memory@80000000", device_type="memory", reg=[0, 0x8000_0000, 0, ram]),
                cpus, soc,
                Node("poweroff", compatible="syscon-poweroff", regmap=syscon, offset=0,
                     value=0x5555),
                Node("reboot", compatible="syscon-reboot", regmap=syscon, offset=0, value=0x7777),
                compatible="course,rv32-platform",
                model="course RV32 platform").set("#address-cells", 2).set("#size-cells", 2)


def main(argv: list[str] | None = None) -> int:
    def size(s: str) -> int:
        return int(s[:-1], 0) << {"K": 10,
                                  "M": 20}[s[-1].upper()] if s[-1].upper() in "KM" else int(s, 0)

    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--output")
    ap.add_argument("--print", metavar="FILE", dest="show")
    ap.add_argument("--ram", type=size, default=64 << 20)
    ap.add_argument("--timebase", type=int, default=10_000_000)
    ap.add_argument("--isa", default="rv32ima")
    ap.add_argument("--bootargs", default="")
    ap.add_argument("--no-plic", dest="plic", action="store_false")
    a = ap.parse_args(argv)
    if a.show:
        print(show(parse(Path(a.show).read_bytes())))
        return 0
    tree = platform(a.ram, a.timebase, a.isa, a.bootargs, a.plic)
    if a.output:
        Path(a.output).write_bytes(flatten(tree))
    else:
        print(show(tree))
    return 0


if __name__ == "__main__":
    sys.exit(main())
