#!/usr/bin/env python3
"""svstruct —— 把综合后网表里的“结构体某一位”翻译回字段名：dut.mem_wb[348] → mem_wb.rd[2]。

用法：python3 tools/svstruct.py FILE.sv [FILE.sv …] -- NAME [NAME …]
      （NAME 写成网表里的样子，比如 dut.mem_wb[348]、dut.ex_mem[403]）

综合把 packed struct 压平成一个长向量，字段名就丢了。这里读 RTL 里的
    typedef enum logic [N:M] {…} 名字;
    typedef struct packed { 类型 字段; … } 名字;
    结构体类型 信号名;
算出每个字段占哪几位（先写的字段在高位），再反查。只认这几种简单写法，够本课程的处理器用。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def _strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def _range_width(rng: str | None) -> int:
    if not rng:
        return 1
    m = re.fullmatch(r"\[\s*(\d+)\s*:\s*(\d+)\s*\]", rng.strip())
    return abs(int(m.group(1)) - int(m.group(2))) + 1 if m else 1


class Structs:
    def __init__(self, files: list[Path]):
        self.enums: dict[str, int] = {}
        self.structs: dict[str, list[tuple[str, str, int | None]]] = {}    # 名字 → [(字段, 类型, 位宽或 None)]
        self.signals: dict[str, str] = {}                                 # 信号名 → 结构体类型
        texts = [_strip_comments(f.read_text(encoding="utf-8", errors="replace")) for f in files]
        for t in texts:
            for m in re.finditer(r"typedef\s+enum\s+(?:logic|bit)?\s*(\[[^\]]+\])?\s*\{.*?\}\s*(\w+)\s*;", t, re.S):
                self.enums[m.group(2)] = _range_width(m.group(1))
            for m in re.finditer(r"typedef\s+struct\s+packed\s*\{(.*?)\}\s*(\w+)\s*;", t, re.S):
                fields = []
                for f in re.finditer(r"([\w:]+)\s*(\[[^\]]+\])?\s+(\w+)\s*;", m.group(1)):
                    typ = f.group(1).split("::")[-1]
                    width = _range_width(f.group(2)) if typ in ("logic", "bit", "reg", "wire") else None
                    fields.append((f.group(3), typ, width))
                self.structs[m.group(2)] = fields
        for t in texts:
            for m in re.finditer(r"^\s*([\w:]+)\s+(\w+)\s*;", t, re.M):
                typ = m.group(1).split("::")[-1]
                if typ in self.structs:
                    self.signals[m.group(2)] = typ

    def width(self, typ: str) -> int:
        if typ in self.enums:
            return self.enums[typ]
        if typ in self.structs:
            return sum(w if w is not None else self.width(t) for _, t, w in self.structs[typ])
        return 1

    def field_at(self, typ: str, bit: int) -> str:
        """typ 类型的第 bit 位（从最低位 0 数）属于哪个字段。"""
        hi = self.width(typ) - 1
        for name, t, w in self.structs[typ]:
            fw = w if w is not None else self.width(t)
            lo = hi - fw + 1
            if lo <= bit <= hi:
                off = bit - lo
                if t in self.structs:
                    return f"{name}.{self.field_at(t, off)}"
                return f"{name}[{off}]" if fw > 1 else name
            hi = lo - 1
        return f"?[{bit}]"

    def decode(self, net: str) -> str:
        """dut.mem_wb[348] → mem_wb.rd[2]；认不出的原样返回（去掉最前面的实例名 dut.）。"""
        m = re.fullmatch(r"(?:.*\.)?(\w+)\[(\d+)\]", net)
        if m and m.group(1) in self.signals:
            return f"{m.group(1)}.{self.field_at(self.signals[m.group(1)], int(m.group(2)))}"
        return re.sub(r"^dut\.", "", net)


def main(argv: list[str]) -> int:
    if "--" not in argv:
        print(__doc__)
        return 2
    k = argv.index("--")
    s = Structs([Path(a) for a in argv[:k]])
    for name in argv[k + 1:]:
        print(f"{name:24s} → {s.decode(name)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
