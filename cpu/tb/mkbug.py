"""从一份正确的源文件生成“只改坏一处”的版本，放进 bugs/。正确的文件改了以后重新运行一次，两边就始终只差那一处。

各处理器目录的 bugs/make.py 这样用：
    from mkbug import make
    make(HERE, [("../../common/lsu.sv", "lh", "原来的文字", "改坏的文字"), …])
生成的文件叫 bugs/lsu__lh.sv：__ 前面是被顶替的文件，后面是错误的名字，make … BUG=lsu__lh 就用它。
要替换的文字在原文件里必须恰好出现一次。
"""
from __future__ import annotations

import sys
from pathlib import Path


def make(folder: Path, bugs: list[tuple[str, str, str, str]]) -> None:
    for src, name, old, new in bugs:
        good = (folder / src).resolve()
        text = good.read_text(encoding="utf-8")
        if text.count(old) != 1:
            sys.exit(f"{good.name}：要替换的文字出现了 {text.count(old)} 次（应为 1 次）：{old[:60]}")
        out = folder / f"{good.stem}__{name}.sv"
        out.write_text(f"// {good.name} 的一份拷贝，改坏了一处。先让测试去找，再来和原文件比较\n" + text.replace(old, new), encoding="utf-8")
        print(f"{out.parent.name}/{out.name}")
