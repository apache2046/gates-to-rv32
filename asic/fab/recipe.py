#!/usr/bin/env python3
"""照着配方做一片晶圆。配方是一个文本文件：一行一个动作，“== 代号 名字”开始一道工序，# 后面是说明。

    python3 -B recipe.py recipes/line.txt                          每道工序之后，在终端里画一张剖面
    python3 -B recipe.py recipes/inverter.txt                      做反相器，做完通电、量尺寸，列出不合格的
    python3 -B recipe.py recipes/inverter.txt --measure            尺寸全部列出来
    python3 -B recipe.py recipes/inverter.txt --film               每道工序存一张图，拼成网页 build/inverter.html
    python3 -B recipe.py recipes/inverter.txt --edit "drop spacer"              少做一道工序
                                              --edit "move tip,sd poly"         把 tip、sd 挪到 poly 前面去做；写 end 是挪到最后
                                              --edit "set anneal 1 anneal 1050 1800"      把 anneal 的第 1 个动作换掉
                                              几处一起改，用分号隔开

开头几行说明材料：
    cell   inv_1                      用真实反相器的掩膜（见 cell.py），或者
    wafer  2400                       一片 2400 nm 宽的空白硅片，和
    mask   LINE 400-800 1200-1600     自己画的掩膜：从左边算起，图形在哪几段（nm）
动作（长度 nm，温度 °C，时间 s）：
    grow     SiO2 4                   硅面上长出氧化硅，要吃掉一点硅
    deposit  poly 180                 四面八方一起长
    sputter  Al 360                   只从上方落下来
    resist   keep P1M                 涂胶、曝光、显影：掩膜上有图形的地方留胶；open 是有图形的地方开窗
             open LICM1 300 shift 60 0        胶多厚（不写是 300）；整块掩膜往右、往上放歪多少
    etch     200 poly Si SiO2/50      垂直往下刻，只刻写出来的材料；/50 是慢五十倍
    wet      200 Si3N4                药水，四面八方一起刻
    implant  As 60 1e15               元素（B P As）、能量 keV、每平方厘米多少个
    anneal   1000 10                  温度、时间
    polish   stop Si3N4               磨到它露出来为止；或者 polish to 610，磨到硅面以上 610
    strip                             去胶
材料：Si SiO2 Si3N4 poly PSG W TiN Al Cu Ta
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import cell
from wafer import MATERIAL, SIGN, Wafer

HERE = Path(__file__).resolve().parent


class RecipeError(Exception):
    """配方写错了：哪一行，错在哪。"""


class Step:
    """一道工序：代号、名字、里面的动作 [(在哪, [词, …]), …]。"""

    def __init__(self, ident: str, title: str):
        self.ident, self.title, self.acts = ident, title, []


class Recipe:
    def __init__(self, text: str):
        self.cell, self.width, self.masks, self.steps = "", 0.0, {}, []
        for no, line in enumerate(text.split("\n"), 1):
            word = line.split("#")[0].split()
            if not word:
                continue
            if word[0] == "==":
                if len(word) < 2:
                    raise RecipeError(f"第 {no} 行：== 后面要有代号")
                self.steps.append(Step(word[1], " ".join(word[2:]) or word[1]))
            elif self.steps:
                self.steps[-1].acts.append((f"第 {no} 行", word))
            else:
                self._head(no, word)
        if not self.width:
            raise RecipeError("开头缺一行 cell 或 wafer")

    def _head(self, no: int, word: list[str]) -> None:
        try:
            if word[0] == "cell" and word[1] == "inv_1":
                self.cell = word[1]
                self.points = cell.walk(0.005)
                self.shapes = cell.polygons()
                self.width = 5.0 * len(self.points)
            elif word[0] == "wafer":
                self.width = float(word[1])
            elif word[0] == "mask":
                self.masks[word[1]] = [tuple(map(float, p.split("-"))) for p in word[2:]]
            else:
                raise RecipeError(f"第 {no} 行：开头只认得 cell inv_1、wafer、mask，或者先写一行 == 代号 名字")
        except (IndexError, ValueError):
            raise RecipeError(f"第 {no} 行：看不懂 {' '.join(word)}") from None

    # ───────── 改配方 ─────────
    def index(self, ident: str) -> int:
        for i, s in enumerate(self.steps):
            if s.ident == ident:
                return i
        raise RecipeError(f"没有代号是 {ident} 的工序，有的是：{' '.join(s.ident for s in self.steps)}")

    def edit(self, text: str) -> None:
        """drop 工序,… ； move 工序,… 到谁前面 ； set 工序 第几个动作 新的动作。几处用分号隔开。"""
        for one in filter(None, (t.split() for t in text.split(";"))):
            if one[0] == "drop" and len(one) == 2:
                for i in one[1].split(","):
                    del self.steps[self.index(i)]
            elif one[0] == "move" and len(one) == 3:
                moved = [self.steps.pop(self.index(i)) for i in one[1].split(",")]
                k = len(self.steps) if one[2] == "end" else self.index(one[2])
                self.steps[k:k] = moved
            elif one[0] == "set" and len(one) > 3 and one[2].isdigit():
                acts = self.steps[self.index(one[1])].acts
                if not 1 <= int(one[2]) <= len(acts):
                    raise RecipeError(f"{one[1]} 有 {len(acts)} 个动作，没有第 {one[2]} 个")
                acts[int(one[2]) - 1] = ("改的这一处", one[3:])
            else:
                raise RecipeError(f"看不懂的改法：{' '.join(one)}（可以写 drop、move、set，见 recipe.py 开头）")

    # ───────── 照着做 ─────────
    def mask(self, name: str, nx: int, d: float, dx: float = 0.0, dy: float = 0.0) -> list[bool]:
        """剖面上每一列，这块掩膜有没有图形。"""
        if self.cell and name in self.shapes:
            return cell.cut(self.shapes[name], self.points, dx / 1000, dy / 1000)
        if name in self.masks:
            return [any(a + dx <= (x + 0.5) * d < b + dx for a, b in self.masks[name]) for x in range(nx)]
        raise RecipeError(f"没有掩膜 {name}，有的是：{' '.join(self.shapes if self.cell else self.masks) or '（一块也没有）'}")

    def run(self, shot=lambda wafer, step: None) -> Wafer:
        """从空白硅片开始，一道一道做；每做完一道，叫一次 shot(晶圆, 工序)。"""
        w = Wafer(self.width, 1450 if self.cell else 400, 1750 if self.cell else 1400)
        self.notes: list[str] = []                                    # 做的时候发现的怪事
        for s in self.steps:
            for where, word in s.acts:
                try:
                    self.act(w, word)
                except RecipeError as e:
                    raise RecipeError(f"{where}：{e}") from None
                except (IndexError, ValueError, KeyError):
                    raise RecipeError(f"{where}：看不懂 {' '.join(word)}") from None
            shot(w, s)
        return w

    def act(self, w: Wafer, word: list[str]) -> None:
        op, arg = word[0], word[1:]
        if op == "grow":
            _known(arg[0], {"SiO2"})
            w.grow(_number(arg[1]))
        elif op in ("deposit", "sputter"):
            _known(arg[0], MATERIAL)
            getattr(w, op)(MATERIAL[arg[0]], _number(arg[1]))
        elif op == "resist":
            _known(arg[0], {"keep", "open"})
            shift = [0.0, 0.0]
            if "shift" in arg:
                i = arg.index("shift")
                shift, arg = [_number(v, -2000) for v in arg[i + 1:i + 3]], arg[:i]
            m = self.mask(arg[1], w.nx, w.d, *shift)
            w.resist([v == (arg[0] == "keep") for v in m], _number(arg[2]) if len(arg) > 2 else 300.0)
        elif op == "etch":
            rates = {}
            for t in arg[1:]:
                name, _, slow = t.partition("/")
                _known(name, MATERIAL)
                rates[MATERIAL[name]] = 1 / _number(slow, 1) if slow else 1.0
            w.etch(_number(arg[0]), rates)
        elif op == "wet":
            for t in arg[1:]:
                _known(t, MATERIAL)
            w.wet(_number(arg[0]), {MATERIAL[t] for t in arg[1:]})
        elif op == "implant":
            _known(arg[0], SIGN)
            w.implant(arg[0], _number(arg[1], 1, 2000), _number(arg[2], 1e8, 1e18))
        elif op == "anneal":
            w.anneal(_number(arg[0], 20, 1400), _number(arg[1], 0, 1e6))
        elif op == "polish" and arg[0] == "to":
            w.polish_to(_number(arg[1]))
        elif op == "polish" and arg[0] == "stop":
            _known(arg[1], MATERIAL)
            if not w.polish_stop(MATERIAL[arg[1]]):
                self.notes.append(f"polish stop {arg[1]}：晶圆上没有 {arg[1]}，不知道磨到哪里停，这一步没有做")
        elif op == "strip" and not arg:
            w.strip()
        else:
            raise RecipeError(f"没有 {' '.join(word)} 这样的动作")


def _known(name: str, allowed) -> None:
    if name not in allowed:
        raise RecipeError(f"不认得 {name}，这里可以写：{' '.join(allowed)}")


def _number(text: str, lo: float = 0, hi: float = 5000) -> float:
    v = float(text)
    if not lo <= v <= hi:
        raise RecipeError(f"{text} 超出了范围 {lo:g} 到 {hi:g}")
    return v


def load(path, edit: str = "") -> Recipe:
    r = Recipe(Path(path).read_text(encoding="utf-8"))
    r.edit(edit)
    return r


def main(argv: list[str]) -> int:
    import picture
    import probe
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    r = load(argv[0], argv[argv.index("--edit") + 1] if "--edit" in argv[:-1] else "")
    if not r.cell:                                                    # 自己画的小配方：一道工序一张字符画
        r.run(lambda w, s: print(f"── {s.title}\n{picture.text(w)}"))
        print("\n".join(r.notes), end="\n" if r.notes else "")
        return 0
    film = picture.Film(HERE / "build" / Path(argv[0]).stem) if "--film" in argv else None
    t0 = time.time()
    w = r.run(film.shot if film else lambda *_: None)
    acts = [a for s in r.steps for _, a in s.acts]
    print(f"{len(r.steps)} 道工序，{len(acts)} 个动作，{sum(a[0] == 'resist' for a in acts)} 次光刻，{time.time() - t0:.1f} s")
    if film:
        print(f"每道工序一张图：{film.page().relative_to(HERE)}")
    lines = probe.report(w, r, "--measure" in argv)
    print("\n".join(r.notes + lines))
    return 0 if lines[-1].startswith("PASS") else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except RecipeError as e:
        sys.exit(f"配方有错：{e}")
