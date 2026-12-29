"""两个互相咬住的门是一个环，时序工具要把环剪开才能算。剪在哪里不能让它自己挑：挑中的那一段在路径里、在 SDF 里都算成 0。

办法：给 a21oi、o21ai 各配一个替身，脚、电容、别的延迟都和原来一样，只是没有从反馈脚 B1 到输出的那一段。把一对门里的一个换成替身，环就没有了，
负载一点不变，另一个门的反馈脚照常有延迟。

    lib(corner)              替身的库文件（从原来的 .lib 里抄出那几个单元，去掉那一段）
    net(text, pick)          网表文字里，名字让 pick 返回真的那些单元换成替身
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from cellnet import LIB  # noqa: E402

KIND = r"sky130_fd_sc_hd__(?:a21oi|o21ai)_\d+"


def group(t: str, at: int) -> int:
    """从 at 起第一个左花括号，到和它配对的右花括号后面。"""
    k = t.index("{", at)
    depth, k = 1, k + 1
    while depth:
        m = re.compile(r"[{}]").search(t, k)
        depth, k = depth + (1 if m[0] == "{" else -1), m.end()
    return k


def lib(corner: str) -> Path:
    out = HERE / "build" / f"twin_{corner}.lib"
    if out.exists() and out.stat().st_mtime > Path(__file__).stat().st_mtime:
        return out
    t = Path(LIB[corner]).read_text(encoding="utf-8")
    first = re.search(r'^\s*cell\s*\(', t, re.M).start()
    cells = []
    for m in re.finditer(rf'^\s*cell\s*\(\s*"?({KIND})"?\s*\)', t, re.M):
        c = t[m.start():group(t, m.start())].replace(m[1], m[1] + "_cut", 1)
        for q in reversed(list(re.finditer(r"^\s*timing\s*\(", c, re.M))):
            end = group(c, q.start())
            if re.search(r'related_pin\s*:\s*"B1"', c[q.start():end]):
                c = c[:q.start()] + "\n" + c[end:]
        cells.append(c)
    if not cells:
        sys.exit(f"{LIB[corner]} 里没有找到 a21oi、o21ai")
    out.parent.mkdir(exist_ok=True)
    out.write_text(re.sub(r'(library\s*\(\s*"?)', r"\1twin_", t[:first], count=1) + "\n".join(cells) + "\n}\n", encoding="utf-8")
    return out


def net(text: str, pick) -> str:
    return re.sub(rf"(?m)^(\s*)({KIND})(\s+\\?)(\S+)", lambda m: f"{m[1]}{m[2]}_cut{m[3]}{m[4]}" if pick(m[4]) else m[0], text)


Q = lambda i: bool(re.match(r"(q_w|mb_b)|.*u_q$", i))                    # noqa: E731  一对里的 q 那一个；读口接在另一个上
N = lambda i: bool(re.match(r"(n_w|ma_b)|.*u_n$", i))                    # noqa: E731
