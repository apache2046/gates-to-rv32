"""从书稿估计一章要花多少时间，全书用同一把尺子；书稿改了，页面上的时间跟着变。

    python3 tools/book/estimate.py            列出全部章节

读一章 = 正文按每分钟 280 个汉字（技术书，边读边想）＋ 每张图、每段代码、每段输出、每个部件、每次先猜后看、每道自测各若干分钟 ＋ 每个实验动手的时间。
练习另外算，按星级。项目的时间主要花在自己动手上，从正文里算不出来，用登记表里写的数。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HAN = re.compile(r"[\u4e00-\u9fff]")
PER = {"fig": 0.7, "code": 1.0, "run": 0.5, "widget": 5.0, "predict": 2.0, "quiz": 1.0, "lab": 6.0}      # 分钟
STARS = {1: 15, 2: 35, 3: 75}


def split(text: str) -> tuple[str, list[int]]:
    """去掉练习、术语、卡片、常见错误这些不用一口气读的块；顺便数出每道练习的星级。"""
    keep, stars, depth, skip = [], [], 0, 0
    for line in text.split("\n"):
        m = re.match(r"^\s*:::\s*(\w+)(.*)$", line)
        if m:
            depth += 1
            if not skip and m.group(1) in ("ex", "terms", "cards", "pits", "deep"):
                skip = depth
                if m.group(1) == "ex":
                    stars.append(max(1, min(3, m.group(2).count("★"))))
        elif re.match(r"^\s*:::\s*$", line):
            if skip == depth:
                skip = 0
            depth -= 1
            continue
        if not skip:
            keep.append(line)
    return "\n".join(keep), stars


def estimate(text: str) -> tuple[int, int]:
    """(读加做实验的分钟数, 全部练习的分钟数)，都取整到 10 分钟。"""
    body, stars = split(text)

    def n(rx: str) -> int:
        return len(re.findall(rx, body, re.M))
    prose = re.sub(r"^\s*@\w+.*?(::.*)?$", lambda m: m.group(1) or "", body, flags=re.M)       # 指令行只留图注
    t = len(HAN.findall(prose)) / 280
    t += PER["fig"] * n(r"^\s*@(?:fig|wave|sch|img)\b") + PER["code"] * n(r"^\s*(?:@(?:code|gen)\b|```\w)") + PER["run"] * n(r"^\s*@run\b")
    t += PER["widget"] * n(r"^\s*@widget\b") + PER["predict"] * n(r"^\s*::: predict") + PER["quiz"] * n(r"^\? ") + PER["lab"] * n(r"^\s*::: lab")
    ex = sum(STARS[s] for s in stars)
    return max(10, round(t / 10) * 10), round(ex / 10) * 10


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "src"))
    import book
    tot = [0, 0]
    for c in book.CHAPTERS:
        p = root / "src" / "ch" / f"{c['id']}.txt"
        if c["kind"] in ("chapter", "project") and p.exists():
            m, x = estimate(p.read_text(encoding="utf-8"))
            mark = "  （项目：用登记表的数）" if c["kind"] == "project" else ""
            print(f"{c['id']:<11} 读和实验 {m:4}   练习 {x:4}   登记表 {c['minutes']:4}{mark}")
            tot[0] += m if c["kind"] == "chapter" else c["minutes"]
            tot[1] += x if c["kind"] == "chapter" else 0
    print(f"合计 读和实验 {tot[0] / 60:.0f} 小时，练习 {tot[1] / 60:.0f} 小时")
