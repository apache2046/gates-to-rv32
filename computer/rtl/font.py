#!/usr/bin/env python3
"""字库 font.txt → font.hex（$readmemh，2048 个字节：第 16 × 编码 + 行号 个，最高位是最左边的点）。

    python3 -B font.py                    写 font.hex
    python3 -B font.py --check            只看 font.hex 是不是最新的
    python3 -B font.py --show Ag&         把几个字放大打印出来
    python3 -B font.py --sheet 文件.png   128 个字排成一张图
"""
from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load() -> list[list[int]]:
    glyphs: dict[int, list[int]] = {}
    for n, line in enumerate((HERE / "font.txt").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("# ") or line == "#":
            continue
        name, first, *rows = line.split()
        code = int(name[1:], 16) if len(name) == 3 and name[0] == "x" else ord(name)
        top = int(first)
        if code in glyphs or code > 127 or top + len(rows) > 16 or any(len(r) not in (7, 8) or set(r) - {".", "#"} for r in rows):
            raise SystemExit(f"font.txt 第 {n} 行写得不对：{line[:40]}")
        bits = [int(r.ljust(8, ".").replace(".", "0").replace("#", "1"), 2) for r in rows]
        glyphs[code] = [0] * top + bits + [0] * (16 - top - len(rows))
    missing = [c for c in range(128) if c not in glyphs]
    if missing:
        raise SystemExit("font.txt 缺这些字：" + " ".join(f"{c:02x}" for c in missing))
    return [glyphs[c] for c in range(128)]


def png(path: str, w: int, h: int, gray: bytes) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\0" + gray[y * w:(y + 1) * w] for y in range(h))
    head = struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def sheet(font: list[list[int]], path: str, zoom: int = 3) -> None:
    w, h = 32 * 9 + 1, 4 * 17 + 1                          # 每个字之间留一条灰线
    px = bytearray(b"\x40" * (w * h))
    for c, g in enumerate(font):
        for y in range(16):
            for x in range(8):
                px[(c // 32 * 17 + 1 + y) * w + c % 32 * 9 + 1 + x] = 255 if g[y] >> (7 - x) & 1 else 0
    big = b"".join(bytes(v for v in px[y * w:(y + 1) * w] for _ in range(zoom)) * zoom for y in range(h))
    png(path, w * zoom, h * zoom, big)


def main() -> int:
    font, args = load(), sys.argv[1:]
    text = "".join(f"{b:02x}\n" for g in font for b in g)
    if args[:1] == ["--show"]:
        for y in range(16):
            print("  ".join("".join("██" if font[ord(c)][y] >> (7 - x) & 1 else "· " for x in range(8)) for c in args[1]))
        return 0
    if args[:1] == ["--sheet"]:
        sheet(font, args[1])
        return 0
    if args[:1] == ["--check"]:
        same = (HERE / "font.hex").exists() and (HERE / "font.hex").read_text() == text
        print("PASS  font.hex 和 font.txt 一致" if same else "FAIL  font.hex 不是最新的：python3 -B rtl/font.py")
        return 0 if same else 1
    (HERE / "font.hex").write_text(text)
    print("font.hex：128 个字，2048 个字节")
    return 0


if __name__ == "__main__":
    sys.exit(main())
