"""练习 judge 的参考答案：先体检每根线、每个单元；功能看全部输入，和自己的定义比；
面积和延迟自己量。三个加起来，正文里的七种一种也漏不掉。
"""
from __future__ import annotations

import judges


def judge(s: dict) -> str | None:
    return judges.health(s) or judges.every(s) or judges.measure(s)
