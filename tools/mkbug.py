"""Make a deliberately broken copy of a design file (for the "bugs/" folders).

    python3 tools/mkbug.py labs/c04_arith/alu.sv labs/c04_arith/bugs/alu_lt.sv \
        "assign lt  = (a[31] == b[31]) ? sum[31] : a[31];" "assign lt  = sum[31];" \
        "写错的版本：直接拿差的符号位当有符号比较的结果"

The old text must occur exactly once.  A header comment with the note is put on top, so the
broken copy always stays in step with the current good file when re-generated.
"""
from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    src, dst, old, new, note = argv[:5]
    text = Path(src).read_text(encoding="utf-8")
    if text.count(old) != 1:
        print(f"{src}: 要替换的文字出现了 {text.count(old)} 次（应为 1 次）")
        return 1
    body = text.replace(old, new)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    one = lambda t: " ".join(t.split())          # noqa: E731  a multi-line change must stay inside the // comment
    Path(dst).write_text(f"// {note}\n// （由 {Path(src).name} 改一处得到：{one(old)}  →  {one(new)}）\n" + body, encoding="utf-8")
    print(f"{dst}: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
