#!/usr/bin/env python3
"""键盘对照表 keys.txt → keys.hex（$readmemh，512 个字节）。

    python3 -B keys.py            写 keys.hex
    python3 -B keys.py --check    只看 keys.hex 是不是最新的

第 {有没有 e0, 按没按 Shift, 扫描码的低 7 位} 个字节：
    00        没有这个键
    01 – 7f   就送这个字节
    80 – ff   送一串：ESC [ 再加低 7 位那个字符；它是数字的话，后面还要一个 ~
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = {"enter": 0x0D, "tab": 0x09, "esc": 0x1B, "space": 0x20, "bs": 0x7F}


def value(word: str) -> int:
    if len(word) > 1 and word[0] == "^":
        return 0x80 | ord(word[1])
    return NAMES[word] if word in NAMES else ord(word)


def table() -> dict[tuple[int, int], int]:
    """(带 e0 的扫描码, 有没有 Shift) → 表里的字节"""
    out = {}
    for n, line in enumerate((HERE / "keys.txt").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("# "):
            continue
        code, *words = line.split()
        c = int(code, 16)
        if len(words) != 2 or c & 0x80 or (c, 0) in out:
            raise SystemExit(f"keys.txt 第 {n} 行写得不对：{line}")
        out[c, 0], out[c, 1] = value(words[0]), value(words[1])
    return out


def main() -> int:
    mem = [0] * 512
    for (code, shift), v in table().items():
        mem[(code >> 8 == 0xE0) << 8 | shift << 7 | code & 0x7F] = v
    text = "".join(f"{v:02x}\n" for v in mem)
    if sys.argv[1:] == ["--check"]:
        same = (HERE / "keys.hex").exists() and (HERE / "keys.hex").read_text() == text
        print("PASS  keys.hex 和 keys.txt 一致" if same else "FAIL  keys.hex 不是最新的：python3 -B rtl/keys.py")
        return 0 if same else 1
    (HERE / "keys.hex").write_text(text)
    print(f"keys.hex：{len(table()) // 2} 个键")
    return 0


if __name__ == "__main__":
    sys.exit(main())
