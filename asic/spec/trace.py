#!/usr/bin/env python3
"""需求追踪：把 PRD、架构规格、微架构规格、验证计划对着读一遍，找出没人管的需求和没有来历的检查。

    python3 spec/trace.py                      对照 spec/ 里的四份文档
    python3 spec/trace.py --run                再把验证计划里的命令真的跑一遍，填上结果
    python3 spec/trace.py --vplan 文件          换一份验证计划
    python3 spec/trace.py --lint 文件           只检查一份 PRD 里的需求写得能不能检查（练习 prd 用）

文档的写法：“R1  标题” 起一条，下面缩进四格写 “键  内容”。R 是需求，A 是架构，M 是微架构，V 是验证项。
“满足”“查”两个键后面写它对应的条目，追踪就靠这两行。
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

# 每个人理解都不一样的词。需求里出现它们，验收时一定吵架
VAGUE = ["尽量", "尽可能", "较快", "较低", "较高", "足够", "良好", "合理", "稳定", "友好", "方便", "及时", "灵敏", "省电", "很快", "大约", "左右", "适当", "正常", "高性能", "低功耗"]
UNIT = (r"%|％|°C|℃|(?:G|M|k)?Hz|(?:m|µ|c)?m²|(?:Ki|Mi|k|M)?B|(?:m|µ|u|n|p)?(?:s|A|V|W|J|F|m|L|l)|[mk]?Ah|[cd]m|k?g|ppm|dB|字节|位|波特|"
        r"[毫微纳]?秒|分|小时|天|年|[毫微千]?[安伏瓦升米克]|厘米|度|个|项|处|片|次|条|颗|倍")
BOUND = (r"≤|≥|<|>|=|±|超过|不低于|不少于|不多于|小于|大于|低于|高于|少于|多于|不到|至少|至多|最多|最少|最长|最短|最大|最小|"
         r"以内|之内|以下|以上|恰好|正好|等于|全部|失败 0|差异 0")


class Item:
    def __init__(self, ident: str, title: str, doc: str, line: int):
        self.id, self.title, self.doc, self.line = ident, title, doc, line
        self.f: dict[str, list[str]] = {}

    def text(self, key: str) -> str:
        return " ".join(self.f.get(key, []))

    def refs(self) -> list[str]:
        return re.findall(r"\b[RAM]\d+\b", self.text("满足") + " " + self.text("查"))


def read(path: Path) -> list[Item]:
    out: list[Item] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"^([RAMV]\d+)\s+(\S.*)$", line)
        if m:
            out.append(Item(m.group(1), m.group(2).strip(), path.name, n))
            continue
        m = re.match(r"^ {4}(\S+)\s+(\S.*)$", line)
        if m and out:
            out[-1].f.setdefault(m.group(1), []).append(m.group(2).strip())
    return out


def measurable(text: str) -> str | None:
    """验收标准能不能检查：说得出不能检查的理由就返回理由。"""
    bad = [w for w in VAGUE if w in text]
    if bad:
        return f"用了说不清的词“{bad[0]}”"
    if not re.search(rf"\d[\d.,]*\s*(?:{UNIT})(?![A-Za-z])", text):
        return "没有带单位的数"
    if not re.search(BOUND, text):
        return "没有说是上限、下限还是必须相等"
    return None


def width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def table(head: list[str], rows: list[list[str]]) -> str:
    w = [max(width(r[i]) for r in [head, *rows]) for i in range(len(head))]
    line = lambda r: "  ".join(c + " " * (w[i] - width(c)) for i, c in enumerate(r)).rstrip()
    return "\n".join([line(head), "  ".join("-" * n for n in w), *map(line, rows)])


def run(cmd: str) -> bool:
    argv = cmd.split()
    r = subprocess.run([argv[0], "-s", *argv[1:]] if argv[0] == "make" else argv, cwd=ROOT, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, errors="replace")
    return r.returncode == 0 and "PASS" in r.stdout and "FAIL" not in r.stdout


def lint(path: Path) -> int:
    """练习：每条需求都要有要求、条件、验收、怎么查四行，而且查得出对错。"""
    items, bad = [i for i in read(path) if i.id[0] == "R"], 0
    for i in items:
        why = [f"没有“{k}”这一行" for k in ("要求", "条件", "验收", "怎么查") if not i.text(k)]
        for k in ("要求", "条件", "怎么查"):
            why += [f"“{k}”里还有说不清的词“{w}”" for w in VAGUE if w in i.text(k)][:1]
        if i.text("验收") and measurable(i.text("验收")):
            why.append("“验收”" + measurable(i.text("验收")))
        if 0 < len(i.text("怎么查")) < 6:
            why.append("“怎么查”太短，看不出要做什么")
        print(f"{'FAIL' if why else '通过'}  {i.id} {i.title}" + ("：" + "；".join(why) if why else ""))
        bad += bool(why)
    if len(items) < 4:
        print(f"FAIL  原来有 4 条需求，现在只剩 {len(items)} 条")
        bad += 1
    print("PASS  四条需求都能检查了" if not bad else f"还有 {bad} 条要改")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prd", type=Path, default=HERE / "prd.txt")
    ap.add_argument("--vplan", type=Path, default=HERE / "vplan.txt")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--lint", type=Path)
    a = ap.parse_args()
    if a.lint:
        return lint(a.lint)
    items = [i for f in (a.prd, HERE / "arch.txt", HERE / "uarch.txt", a.vplan) for i in read(f)]
    by = {i.id: i for i in items}
    kind = lambda k: [i for i in items if i.id[0] == k]
    holes: list[str] = []

    # 一、每条指向别处的引用都要存在；二、每条需求能不能检查；三、有没有人做、有没有人查
    for i in items:
        for r in i.refs():
            if r not in by:
                holes.append(f"{i.id}（{i.title}）指向 {r}，可是没有这一条：要么写错了编号，要么需求已经删掉、检查忘了删")
    result: dict[str, str] = {}
    for v in kind("V"):
        cmd = v.text("命令")
        if not cmd.startswith(("make", "python3")):
            result[v.id] = "未做"
        elif a.run:
            print(f"… {v.id} {cmd}", file=sys.stderr, flush=True)
            result[v.id] = "通过" if run(cmd) else "没过"
        why = measurable(v.text("通过")) if any(w in v.text("通过") for w in VAGUE) else None
        if why:
            holes.append(f"{v.id}（{v.title}）的通过标准“{v.text('通过')}”{why}")
    rows = []
    for r in kind("R"):
        why = measurable(r.text("验收"))
        if why:
            holes.append(f"{r.id}（{r.title}）的验收标准{why}")
        who = [i.id for i in items if i.id[0] in "AM" and r.id in i.refs()]
        chk = [i.id for i in kind("V") if r.id in i.refs()]
        if not who:
            holes.append(f"{r.id}（{r.title}）没有人实现：架构规格里没有一节说满足它")
        if not chk:
            holes.append(f"{r.id}（{r.title}）没有人查：验证计划里没有一项提到它")
        res = [result.get(v, "") for v in chk]
        state = "" if not chk else next((x for x in ("没过", "未做") if x in res), "通过" if a.run else "")
        rows.append([r.id, r.title, r.text("验收"), " ".join(who) or "—", " ".join(chk) or "—"] + ([state or "—"] if a.run else []))
    print(table(["需求", "", "验收标准", "谁来做", "谁来查"] + (["结果"] if a.run else []), rows))
    print()
    for h in holes:
        print("漏洞  " + h)
    if holes:
        print(f"FAIL  {len(holes)} 处漏洞")
        return 1
    print(f"{'' if '没过' in result.values() else 'PASS  '}{len(rows)} 条需求，每一条都有人做、有人查")
    for state in ("没过", "未做"):
        who = [v for v, s in result.items() if s == state]
        if who:
            print(f"{'FAIL' if state == '没过' else '注意'}  {state}：" + "、".join(f"{v}（{by[v].title}）" for v in who))
    return 1 if "没过" in result.values() else 0


if __name__ == "__main__":
    sys.exit(main())
