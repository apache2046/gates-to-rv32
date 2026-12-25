#!/usr/bin/env python3
"""把自己写的用户程序带进 Linux，不用重新编译内核。

    python3 -B pack.py build/hello.elf … -o build/extra.cpio        每个 ELF 变成 /root 里的一个程序

两步：1. ELF → bFLT。没有 MMU 的内核用的可执行文件格式：64 字节的文件头，后面是代码、数据，和一张“哪些字里存着绝对地址”的表；
         内核把它装到哪里，就给表里的每个字加上起点（格式见内核的 include/linux/flat.h）。
      2. 打成 cpio 包（newc 格式）。内核把自带的根文件系统展开以后，会接着展开设备树里 linux,initrd-start 指着的这一包。
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

R_RISCV_32 = 1                                   # 重定位的种类：这个字里存着一个绝对地址


def sections(data: bytes) -> dict[str, tuple[int, bytes, int, int]]:
    """ELF 的各段：名字 → （地址，内容，类型，大小）"""
    at, each, n, names = struct.unpack_from("<I", data, 32)[0], *struct.unpack_from("<HHH", data, 46)
    heads = [struct.unpack_from("<10I", data, at + i * each) for i in range(n)]
    table = heads[names][4]

    def name(h):
        return data[table + h[0]:data.index(b"\0", table + h[0])].decode()
    return {name(h): (h[3], data[h[4]:h[4] + h[5]] if h[1] != 8 else b"", h[1], h[5]) for h in heads if h[1]}


def flat(path: Path, stack: int = 8192) -> bytes:
    data = path.read_bytes()
    if data[:4] != b"\x7fELF" or struct.unpack_from("<H", data, 18)[0] != 243 or data[4] != 1:
        raise SystemExit(f"pack.py：{path} 不是 32 位 RISC-V 的 ELF")
    s = sections(data)
    entry = struct.unpack_from("<I", data, 24)[0]
    text = s[".text"][1]
    at_data, body = (s[".data"][0], s[".data"][1]) if ".data" in s else (len(text), b"")
    bss = s[".bss"][3] if ".bss" in s else 0
    text += bytes(at_data - len(text))
    image = bytearray(text + body)
    fix = []
    for name, (_, content, kind, _) in s.items():               # 链接时用了 --emit-relocs，每个存着绝对地址的字都有一条记录
        if kind == 4 and name in (".rela.text", ".rela.data"):
            for k in range(0, len(content), 12):
                where, info, _ = struct.unpack_from("<IIi", content, k)
                if info & 255 == R_RISCV_32:
                    fix.append(where)
                    image[where:where + 4] = image[where:where + 4][::-1]      # 规定这些字在文件里按大端存
    end = 64 + len(image)
    head = b"bFLT" + struct.pack(">10I", 4, 64 + entry, 64 + len(text), end, end + bss, stack, end, len(fix), 1, 0)
    return head + bytes(64 - len(head)) + image + b"".join(struct.pack(">I", w) for w in fix)


def cpio(files: list[tuple[str, int, bytes]]) -> bytes:
    out = b""
    for k, (name, mode, data) in enumerate([*files, ("TRAILER!!!", 0, b"")]):
        fields = (k + 1, mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(name) + 1, 0)
        out += b"070701" + b"".join(b"%08X" % f for f in fields) + name.encode() + b"\0"
        out += bytes(-len(out) % 4) + data
        out += bytes(-len(out) % 4)
    return out


def main() -> int:
    args = sys.argv[1:]
    if len(args) < 3 or args[-2] != "-o":
        print(__doc__)
        return 2
    files = []
    for a in args[:-2]:
        program = flat(Path(a))
        files.append((f"root/{Path(a).stem}", 0o100755, program))
        print(f"{a} → /root/{Path(a).stem}：{len(program)} 字节")
    Path(args[-1]).write_bytes(cpio(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
