"""练习的附加检查：功能对不对由测试台说了算，这里只看“用了什么、用了多少”。

    python3 judge.py 练习名 源文件
"""
import re
import sys
from pathlib import Path

name, path = sys.argv[1], sys.argv[2]
text = Path(path).read_text(encoding="utf-8")
code = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)          # 注释不算
body = code.partition(");")[2].rpartition("endmodule")[0]           # 端口列表之后、endmodule 之前
stmts = [" ".join(s.split()) for s in body.split(";") if s.strip()]


def fail(msg: str) -> None:
    print(f"FAIL  {name}：{msg}")
    sys.exit(1)


def only(kinds: str, what: str) -> None:
    """模块体里的每一句都必须以 kinds 里的词开头。"""
    for s in stmts:
        if not re.match(rf"({kinds})\b", s):
            fail(f"这道题只许用 {what}，这一句不行：{s}")


def count(kind: str) -> int:
    """某种原语用了几个；一句里可以写好几个：nand g1 (…), g2 (…)"""
    return sum(len(re.findall(r"\([^()]*\)", s)) for s in stmts if re.match(rf"{kind}\b", s))


if name == "demorgan":
    for s in stmts:
        if re.search(r"~\s*\(", s):
            fail(f"还有取反停在括号外面，继续往里推：{s}")
        if re.match(r"(nand|nor|xnor|not)\b", s):
            fail("这道题练的是改写式子，请用 assign")
elif name == "xor_nand":
    only("wire|logic|nand", "wire 声明和 nand")
    n = count("nand")
    print(f"用了 {n} 个与非门" + ("，这是最少的个数" if n == 4 else "；最少只要 4 个" if n > 4 else ""))
elif name == "aoi21_sw":
    only("wire|supply0|supply1|pmos|nmos", "wire、supply0 / supply1、pmos、nmos")
    n = count("pmos") + count("nmos")
    print(f"用了 {n} 个晶体管")
    if n > 6:
        fail("6 个就够了。看看是不是有哪个输入在同一半里用了两次")
elif name == "segb":
    from gatecount import synth
    cells = synth(path, "segb", "-noabc")[0]
    two = sum(v for k, v in cells.items() if k != "非")
    print(f"照代码搭：{two} 个二输入门，{cells.get('非', 0)} 个非门")
    if two > 4:
        fail("不算非门，最多只许用 4 个门。再看看卡诺图：圈能不能画得更大？无关项用上了吗？")
