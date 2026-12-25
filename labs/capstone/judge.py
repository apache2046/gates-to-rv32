#!/usr/bin/env python3
"""检查一页需求写得能不能用：python3 judge.py 文件

它不懂你的题目，只看写法：每条需求有没有写怎样检查，有没有数字，有没有说不清的词；
不做什么、最大的风险、每个周末能演示什么，写了没有。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# 这些词没法检查：两个人对着同一个结果，可以一个说做到了，一个说没有
VAGUE = ("尽量", "尽可能", "高性能", "常见", "主流", "等等", "较快", "较高", "友好", "灵活", "基本上")
# 这几个要看旁边有没有数字：“帧率稳定在 60”说得清，“稳定可靠”说不清
LOOSE = ("稳定", "可靠", "高效", "完善", "良好", "优化")
PARTS = ("需求", "不做", "风险", "计划")
CHECK, DEMO = "怎样检查：", "周末演示："


def has_number(req: str) -> bool:
    return bool(re.search(r"\d", re.sub(r"^R\d+", "", req)))


def fuzzy(what: str) -> str:
    """没法检查的那个词；没有就是空串"""
    return next((w for w in VAGUE if w in what), "") or next((w for w in LOOSE if w in what and not has_number(what)), "")


def split(text: str) -> tuple[dict[str, str], dict[str, list[str]]]:
    head, body, part = {}, {p: [] for p in PARTS}, ""
    text = re.sub(r"(怎样检查|周末演示|一句话) *:", r"\1：", text)       # 半角的冒号也认
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s in PARTS:
            part = s
        elif part and line[0] in " \t" and body[part]:             # 缩进的一行接着上一行
            body[part][-1] += s
        elif part:
            body[part].append(s)
        elif "：" in s:
            k, _, v = s.partition("：")
            head[k.strip()] = v.strip()
    return head, body


def judge(text: str) -> list[tuple[bool, str]]:
    head, body = split(text)
    out: list[tuple[bool, str]] = []

    def say(ok: bool, good: str, bad: str) -> None:
        out.append((ok, good if ok else bad))

    one = head.get("一句话", "")
    word = fuzzy(one)
    say(bool(one) and len(one) <= 60 and not word, "一句话说清了要做什么",
        "没有“一句话：”这一行" if not one else f"“一句话”有 {len(one)} 个字，删到 60 个以内" if not word else f"“一句话”里的“{word}”没有说出要做什么")
    reqs = body["需求"]
    say(len(reqs) >= 5, f"{len(reqs)} 条需求", f"只有 {len(reqs)} 条需求，至少写 5 条：接口、功能、边角情形、性能、上板或者集成")
    for r in reqs:
        name = r.split()[0]
        what, _, how = r.partition(CHECK)
        if fuzzy(what):
            out.append((False, f"{name}  “{fuzzy(what)}”没法检查，换成一个数，或者一个看得见的结果"))
        elif not how.strip():
            out.append((False, f"{name}  没有写“{CHECK}”。想不出怎样检查，多半是还没有想清楚要什么"))
        elif len(how.strip()) < 6:
            out.append((False, f"{name}  怎样检查只写了“{how.strip()}”：写出运行什么命令、用什么量、看见什么算过"))
        else:
            out.append((True, f"{name}  有检查的办法"))
    numbers = sum(has_number(r.partition(CHECK)[0]) for r in reqs)
    say(numbers >= 3, f"{numbers} 条需求里有数字", f"只有 {numbers} 条需求里有数字，至少 3 条：多快、多大、多少次、多久")
    say(len(body["不做"]) >= 2, "写了不做什么", "“不做”至少写两条：它能在半路上拦住你")
    say(any("→" in x for x in body["风险"]), "写了最大的风险，和怎样早点知道", "“风险”写成：最担心的事 → 哪一周用什么办法先试一试")
    weeks = body["计划"]
    demo = [w for w in weeks if w.partition(DEMO)[2].strip()]
    say(3 <= len(weeks) <= 16 and len(demo) == len(weeks), f"{len(weeks)} 周的计划，每个周末都有东西可以演示",
        f"计划有 {len(weeks)} 周，其中 {len(weeks) - len(demo)} 周没有写“{DEMO}”")
    lines = sum(1 for x in text.splitlines() if x.strip())
    say(lines <= 45, "一页写得下", f"有 {lines} 行，删到一页（45 行）以内")
    return out


def main() -> int:
    res = judge(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for ok, text in res:
        print(f"{'ok  ' if ok else 'FAIL'}  {text}")
    bad = sum(not ok for ok, _ in res)
    print("PASS  spec：这一页可以拿去给别人看了" if not bad else f"FAIL  spec：{bad} 处要改")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
