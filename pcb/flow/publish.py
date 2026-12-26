#!/usr/bin/env python3
"""把 build/ 里做好的结果收到 out/：书里的图和数都从 out/ 来，没有 KiCad 的读者也有得看。

    publish.py count4            收结果。时间和路径换成固定的（lib/settle.py），再算一份 stats.json
    publish.py count4 --sch      只收原理图那一半：图纸、插图、网表
    publish.py count4 --check    不收，只比较：重做一遍的结果，和 out/ 里的是不是一个字节也不差

times.json 是真的量出来的用时，每次都不一样，比较时不算。
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

from lib import board, net2sv, stats
from lib.settle import settle, slim

FOLDERS = ("fab", "layers", "page")


def collect(b, dst: Path, sch: bool = False) -> None:
    """build/ 里要留下来的东西抄到 dst，时间和路径换掉。"""
    n = b.NAME
    keep = [f"{n}.kicad_pro", f"{n}.kicad_sch", "sym-lib-table", "fp-lib-table", f"{n}.net"]
    if not sch:
        keep += [f"{n}.kicad_pcb", "board.json", "routes.json", "times.json", "front.svg",
                 "back.svg"]
    for d in ("page",) if sch else FOLDERS:
        shutil.copytree(b.BUILD / d, dst / d)
    for f in keep:
        shutil.copyfile(b.BUILD / f, dst / f)
    if not sch:
        slim(dst / f"{n}.kicad_pcb")
        text = json.dumps(stats.collect(b, b.BUILD), ensure_ascii=False, indent=1)
        (dst / "stats.json").write_text(text + "\n", encoding="utf-8")
    for f in sorted(p for p in dst.rglob("*") if p.is_file()):
        settle(f, b.DATE)
    (dst / f"{b.TOP}.sv").write_text(net2sv.convert(b, dst / f"{n}.net"), encoding="utf-8")


def names(folder: Path) -> set[Path]:
    return {f.relative_to(folder) for f in folder.rglob("*") if f.is_file()}


def compare(b, new: Path, files: set[Path], old: set[Path]) -> int:
    changed = {f for f in files & old if (new / f).read_bytes() != (b.OUT / f).read_bytes()}
    differ = sorted(f for f in (files ^ old) | changed if f.name != "times.json")
    for f in differ[:12]:
        print(f"  不一样：{f}")
    print(f"{'FAIL' if differ else 'PASS'}  {b.NAME}：重做一遍，{len(files)} 个文件里 "
          f"{len(differ)} 个和 out/ 不一样")
    return 1 if differ else 0


def main() -> int:
    ap = board.parser(__doc__)
    ap.add_argument("board")
    ap.add_argument("--sch", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    b = board.load(a.board)
    need = [f"{b.NAME}.net", "page"]
    if not a.sch:
        need += ["routes.json", f"{b.NAME}.kicad_pcb", *FOLDERS]
    lack = [f for f in need if not (b.BUILD / f).exists()]
    if lack:
        sys.exit(f"build/ 里还没有 {' '.join(lack)}：先把板子做完（make board B={a.board}）")
    with tempfile.TemporaryDirectory(dir=b.BUILD) as tmp:
        new = Path(tmp)
        collect(b, new, a.sch)
        files = names(new)
        folders = {f.parts[0] for f in files if len(f.parts) > 1}
        old = names(b.OUT) if b.OUT.is_dir() else set()
        old = {f for f in old if f in files or f.parts[0] in folders}       # out/ 里别人放的文件不动
        if a.check:
            return compare(b, new, files, old)
        for f in old - files:                                  # 上一次留下的、现在没有了的
            (b.OUT / f).unlink()
        for f in files:
            (b.OUT / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(new / f, b.OUT / f)
    size = {f: (b.OUT / f).stat().st_size for f in files}
    big = max(size, key=size.get)
    print(f"{board.show(b.OUT)}：{len(files)} 个文件，{sum(size.values()) // 1024} KB；"
          f"最大的是 {big}，{size[big] // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
