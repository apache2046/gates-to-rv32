"""送去工厂的一套文件：读进来，变成每一层的黑白图、一张钻孔表和一张网表。

哪个文件是哪一层，不看文件名，看 .gbrjob 里写的（每个 Gerber 文件开头的 %TF.FileFunction 也写着同样的话）。
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import drill
import etest
import gerber
from bitmap import Bitmap, circle

OUT = Path(__file__).resolve().parents[1] / "flow" / "out"        # 书里两块板的生产文件，由 pcb/flow 从 KiCad 导出


class Files:
    def __init__(self, board: str = "count4", res: int = 100, folder: Path | None = None):
        self.dir, self.res = Path(folder) if folder else OUT / board / "fab", res
        job = json.loads(next(self.dir.glob("*.gbrjob")).read_text(encoding="utf-8"))
        self.name = job["GeneralSpecs"]["ProjectId"]["Name"]
        self.thick = job["GeneralSpecs"]["BoardThickness"]
        self.stack = job["MaterialStackup"]
        self.path = {f["FileFunction"]: self.dir / f["Path"] for f in job["FilesAttributes"]}
        outline = [q for s in self.shapes("Profile") for q in s.at]
        self.w, self.h = max(x for x, _ in outline), max(y for _, y in outline)
        self.holes = drill.read((self.dir / f"{self.name}-PTH.drl").read_text(encoding="utf-8"))
        self.points = etest.read_d356((self.dir / f"{self.name}.d356").read_text(encoding="utf-8"))

    def shapes(self, function: str) -> list[gerber.Shape]:
        return gerber.read(self.path[function].read_text(encoding="utf-8"))

    def blank(self) -> Bitmap:
        return Bitmap(self.w, self.h, self.res)

    def layer(self, function: str) -> Bitmap:
        return gerber.paint(self.shapes(function), self.blank())

    def copper(self) -> list[str]:
        """各层铜的名字，从正面到背面。"""
        return sorted((f for f in self.path if f.startswith("Copper")), key=lambda f: int(f.split(",")[1][1:]))

    def tented(self, x: float, y: float) -> bool:
        """这个孔盖着阻焊吗（过孔多半是，插元件的孔不是）。网表里写着。"""
        return min((p for p in self.points if p.hole), key=lambda p: abs(p.x - x) + abs(p.y - y)).masked

    def outline(self) -> Bitmap:
        """外形线围起来的那一块。线是一段一段给的，先接成一圈。"""
        left = [list(s.at) for s in self.shapes("Profile")]
        ring = left.pop()
        while left:
            end = ring[-1]
            k, flip = min(((k, f) for k in range(len(left)) for f in (False, True)),
                          key=lambda t: sum(abs(u - v) for u, v in zip(left[t[0]][-1 if t[1] else 0], end)))
            ring += left.pop(k)[::-1 if flip else 1][1:]
        b = self.blank()
        b.fill(ring)
        return b

    def drilled(self, b: Bitmap) -> Bitmap:
        """把孔从图上挖掉。"""
        for x, y, d in self.holes:
            b.fill(circle(x, y, d), False)
        return b


def spoil(bug: Path, board: str = "count4") -> tuple[Path, dict[str, str]]:
    """照 bugs/ 里的一份说明，把生产文件抄一份、改坏一处。返回新的文件夹，和说明里写的各项。"""
    said = dict(t.split("：", 1) for t in bug.read_text(encoding="utf-8").strip().split("\n"))
    out = Path(__file__).resolve().parent / "build" / f"bad_{bug.stem}"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(OUT / board / "fab", out)
    f = out / said["文件"]
    text = f.read_text(encoding="utf-8")
    if "找" in said:
        if text.count(said["找"]) != 1:
            raise SystemExit(f"{bug.name}：{f.name} 里找到 {text.count(said['找'])} 处“{said['找']}”，应该正好 1 处")
        text = text.replace(said["找"], said["换"])
    else:                                                          # 左右翻过来
        text = re.sub(r"X(-?\d{4,})", lambda m: f"X{round(float(said['镜像']) * 1e6) - int(m.group(1))}", text)
    f.write_text(text, encoding="utf-8")
    return out, said
