#!/usr/bin/env python3
"""检查书稿的文字和结构是否合乎 src/WRITING.txt。

    python3 tools/book/prose.py fsm timing     检查这几章
    python3 tools/book/prose.py                全部已有的书稿
    python3 tools/book/prose.py --stats        只打印每章的结构统计

ERR 一定要改；看 是“多半该改”，逐条看过、确实合适就可以留着。
检查时跳过代码、命令、图注以外的指令参数。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from env import ROOT  # noqa: E402

SRC = ROOT / "src"
HAN = r"\u3400-\u9fff"

# (级别, 正则, 说明)
WORDS = [
    ("ERR", r"值得注意的是|值得一提|总而言之|综上所述|不难发现|不难看出|众所周知|在当今|深入探讨|赋能|至关重要|毋庸置疑|本章将|让我们|我们来|小伙伴|大神|干货|保姆级|一文搞懂", "套话"),
    ("看", r"简单地|显然|只需(?!要)|轻松|强大的|完美|优雅", "对读者未必如此，说具体的"),
    ("看", r"前者|后者|上述|如下所示|如上所述|该模块|该信号|此处|从而|进而|旨在|得以", "书面腔，直接说是哪个"),
    ("看", r"(?<!其)(?<!吉)[他她](?!们|人|山|乡|国)", "指人时用“他们”或角色名"),
    ("看", r"我们(?!的)", "多用“你”，或者去掉主语"),
    ("ERR", r"寄存器文件", "统一写：寄存器堆"),
    ("ERR", r"测试平台|测试基准", "统一写：测试台"),
    ("ERR", r"(?<!（)(前递|旁路转发|数据前推)", "统一写：forwarding（第一次出现时括号里写前递）"),
    ("ERR", r"(?<!（)(数据冒险|控制冒险|结构冒险|冒险单元)", "统一写：hazard"),
    ("ERR", r"例外(?=处理|程序|向量|原因|与中断|和中断)|中断与例外", "exception 统一写：异常"),
    ("看", r"高速缓存|(?<!帧)(?<!写)缓存(?!器)(?!起来)(?!了)(?!命令)", "cache 直接写 cache"),
    ("看", r"时延|迟延", "统一写：延迟（ns）或 latency（周期数）"),
    ("看", r"仿真平台|验证平台", "统一写：测试台 / 验证环境"),
    ("看", r"时钟域交叉|跨时钟处理", "统一写：跨时钟域"),
    ("看", r"建立时间违规|时序违规", "统一写：违例"),
    ("ERR", r"。。|，，|；；|：：(?!:)", "标点重复"),
]


def strip_code(line: str) -> str:
    """去掉行内代码、链接目标、上下标之类，只留下读者读到的字。代码换成一个占位的 x，用来检查空格。"""
    s = re.sub(r"(`+)(.+?)\1", "\x01", line)
    s = re.sub(r"\[\[([a-z0-9_]*)(#[\w-]+)?\|([^\]]+)\]\]", r"\3", s)
    s = re.sub(r"\[\[([a-z0-9_]+)(#[\w-]+)?\]\]", "\x02", s)
    s = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", s)
    s = re.sub(r"\{t:[\w-]+\|([^}]+)\}", r"\1", s)
    s = re.sub(r"\{(t|fig|lab|ex):[\w-]+\}", "\x02", s)
    s = re.sub(r"</?[a-z]+[^>]*>", "", s)
    return s


def readable(lines: list[str]):
    """逐行给出（行号, 种类, 文字）：正文、标题、图注；跳过代码块和指令参数。"""
    code = False
    for i, raw in enumerate(lines, 1):
        t = raw.strip()
        if t.startswith("```"):
            code = not code
            continue
        if code or not t:
            continue
        if re.match(r"@[a-z]+\b", t):
            if " :: " in t:
                yield i, "cap", t.split(" :: ", 1)[1]
            continue
        if raw.startswith("   ") and re.search(r'\b(rows|must|marks|keep|drop|cmd|vcd|run)="', t):       # 续行的指令参数
            if " :: " in t:
                yield i, "cap", t.split(" :: ", 1)[1]
            continue
        m = re.match(r"#{1,3}\s+(.*?)(\s*\{#[\w-]+\})?$", t)
        if m:
            yield i, "head", m.group(1)
            continue
        m = re.match(r":::\s*[a-z]+\s*(.*)$", t)
        if m:
            if m.group(1):
                yield i, "title", re.sub(r"^(labs|cpu|soc|fpga|asic|iss)\S*\s+|\s*\{#[\w-]+\}$|^\S+\s+★+\s*", "", m.group(1))
            continue
        if t in (":::", "+++", "---") or re.match(r"\+\+\+\s", t) or re.fullmatch(r"\|[\s:|-]+\|", t):
            continue
        yield i, "text", t


def check(cid: str) -> tuple[list[str], list[str]]:
    path = SRC / "ch" / f"{cid}.txt"
    lines = path.read_text(encoding="utf-8").split("\n")
    err, look = [], []

    def add(level, i, why, bit):
        (err if level == "ERR" else look).append(f"  {level:<3} {path.name}:{i}  {why}：{bit}")
    dash = 0
    for i, kind, raw in readable(lines):
        s = strip_code(raw)
        for level, rx, why in WORDS:
            for m in re.finditer(rx, s):
                add(level, i, why, "…" + s[max(0, m.start() - 10):m.end() + 10].replace("\x01", "`…`").replace("\x02", "[链接]") + "…")
        plain = re.sub(r"[*=]{1,2}", "", s)
        for m in re.finditer(rf"[{HAN}][A-Za-z0-9]|[A-Za-z0-9%][{HAN}]", plain):
            add("ERR", i, "中英文之间要空一格", "…" + plain[max(0, m.start() - 8):m.end() + 8] + "…")
        for m in re.finditer(rf"[{HAN}](\x01)|(\x01)[{HAN}]", s):
            add("ERR", i, "反引号代码和中文之间要空一格", "…" + s[max(0, m.start() - 8):m.end() + 8].replace("\x01", "`…`") + "…")
        for m in re.finditer(rf"[{HAN}][,;:?!()]|[,;:?!][{HAN}]", s):
            add("ERR", i, "中文里要用中文标点", "…" + s[max(0, m.start() - 8):m.end() + 8] + "…")
        for m in re.finditer(r"(?<![\w.])\d+(~|～|-)\d+(?![\w-])", s):
            if not re.match(r"\d{4}-\d\d", m.group()):
                add("看", i, "范围写成 0 – 31", "…" + s[max(0, m.start() - 6):m.end() + 6] + "…")
        if re.search(rf"[{HAN}]\s*\"|\"\s*[{HAN}]", s) and kind != "cap":
            add("看", i, "引号用“”", s[:40])
        dash += s.count("——")
        if kind == "head" and len(re.sub(r"[\x01\x02]", "xxxx", s)) > 24:
            add("看", i, "标题偏长", s)
        if kind == "text" and len(s) > 330 and not s.startswith("|"):
            add("看", i, f"一段 {len(s)} 个字，拆开", s[:24] + "…")
    if dash > 6:
        add("看", 0, "破折号", f"全章用了 {dash} 处")
    return err, look


def structure(cid: str, kind: str) -> list[str]:
    t = (SRC / "ch" / f"{cid}.txt").read_text(encoding="utf-8")
    n = {k: len(re.findall(rf"^\s*:::\s*{k}\b", t, re.M)) for k in ("key", "pits", "check", "quiz", "terms", "cards", "lab", "predict", "ex", "deep", "ask", "real", "rule")}
    n["fig"] = len(re.findall(r"^\s*@(fig|wave|sch|img)\b", t, re.M))
    n["gen"] = len(re.findall(r"^\s*@gen\b", t, re.M))
    n["widget"] = len(re.findall(r"^\s*@widget\b", t, re.M))
    n["run"] = len(re.findall(r"^\s*@run\b", t, re.M))
    n["must"] = len(re.findall(r"\bmust=", t))
    n["fill"] = len(re.findall(r"^= ", t, re.M))
    n["q"] = len(re.findall(r"^\? ", t, re.M))
    card = re.search(r"^:::\s*cards\s*\n(.*?)^:::", t, re.M | re.S)
    n["card"] = len([x for x in card.group(1).split("\n") if " :: " in x]) if card else 0
    n["kb"] = len(t.encode()) // 1024
    out = [f"{cid:<12} {n['kb']:3} KB · 图 {n['fig']}+{n['gen']} · 部件 {n['widget']} · 实验 {n['lab']} · 命令 {n['run']}（must {n['must']}）· 先猜 {n['predict']} · 练习 {n['ex']} · 自测 {n['q']}（填空 {n['fill']}）· 卡片 {n['card']}"]
    if kind == "chapter":
        lack = [k for k in ("key", "pits", "check", "quiz", "terms", "cards") if not n[k]]
        if lack:
            out.append(f"  看  缺少这些块：{' '.join(lack)}")
        for name, have, need in (("图", n["fig"] + n["gen"], 4), ("实验", n["lab"], 3), ("先猜后看", n["predict"], 1), ("练习", n["ex"], 4), ("自测题", n["q"], 5), ("填空题", n["fill"], 1), ("卡片", n["card"], 8)):
            if have < need:
                out.append(f"  看  {name}只有 {have}，至少要 {need}")
        if n["run"] and n["must"] < n["run"] * 0.6:
            out.append(f"  看  {n['run']} 条 @run 里只有 {n['must']} 处 must=：正文引用的数字要绑住")
    return out


def main() -> int:
    sys.path.insert(0, str(SRC))
    import book
    kinds = {c["id"]: c["kind"] for c in book.CHAPTERS} | {"index": "special"}
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ids = args or [c for c in kinds if (SRC / "ch" / f"{c}.txt").exists()]
    n_err = 0
    for cid in ids:
        if not (SRC / "ch" / f"{cid}.txt").exists():
            print(f"{cid}：还没有书稿")
            continue
        print("\n".join(structure(cid, kinds.get(cid, "chapter"))))
        if "--stats" in sys.argv:
            continue
        err, look = check(cid)
        n_err += len(err)
        print("\n".join(err + look) if err or look else "  文字没有发现问题")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
