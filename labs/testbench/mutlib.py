"""自动改坏一份设计，每次只改一处。mutate.py 和练习的裁判共用这个文件。

limited(命令) 限时运行一条命令。mutants(全文) 返回一串 (行号, 说明, 改坏以后的全文)。只动模块里面的语句，端口、参数和注释不动。改法有五类：
    运算符      ==、!=、&&、||、+、- 换成对面的那一个；去掉 !；常数 0 和 1 对调
    条件        if 的条件写死成 1 或 0
    用到的信号  换成 0、1、取反；一位的信号还依次换成别的一位信号，多位的换成名字相近的那一个
    下标        取反，或换成名字相近的那一个
    赋值        删掉一条 <=
"""
import re
import subprocess

OPS = {"==": "!=", "!=": "==", "&&": "||", "||": "&&", " + ": " - ", " - ": " + ", "1'b1": "1'b0", "1'b0": "1'b1", "'0": "'1"}
PAIRS = [("wr_", "rd_"), ("in_", "out_"), ("push", "pop")]      # 名字相近、容易写混的
SKIP = {"clk", "rst"}



def limited(cmd, cpu=3, cwd=None):
    """运行一条命令，返回 (退出码, 输出)。限的是它用掉的 CPU 时间，不是钟表时间：
    挂住的仿真一直占着 CPU，三秒就会被停掉；机器忙的时候只是等得久，不会被误当成挂住。"""
    p = subprocess.run(["sh", "-c", 'ulimit -t "$0"; exec "$@"', str(cpu), *cmd], cwd=cwd,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def partner(name):
    for a, b in PAIRS:
        if a in name:
            return name.replace(a, b)
        if b in name:
            return name.replace(b, a)
    return None


def declared(lines):
    """模块里声明过的信号：{名字: 是不是只有一位}。"""
    out = {}
    for line in lines:
        m = re.match(r"\s*(?:input|output)?\s*logic\b(.*)", re.sub(r"//.*", "", line))
        if m:
            wide = "[" in m[1]
            for name in re.findall(r"\b([a-z]\w*)\b", re.sub(r"\[[^\]]*\]|=[^,;]*", "", m[1])):
                out[name] = not wide
    return out


def closing(s, i):
    """s[i] 是左括号，返回配对的右括号的位置。"""
    depth = 0
    for j in range(i, len(s)):
        depth += (s[j] == "(") - (s[j] == ")")
        if depth == 0:
            return j
    return -1


def written(code):
    """这一行里被赋值的那些信号的位置：它们是“写”，不是“用到”。"""
    return {m.start(1) for m in re.finditer(r"(?:assign +|\) +|^\s*|begin +|else +)([a-z]\w*)(?:\[[^\]]*\])? *(?:<=|=(?!=))", code)}


def edits(code, signals):
    """一行代码的全部改法：(从哪, 到哪, 换成什么, 说明)。"""
    out = []

    def add(a, b, new, what):
        out.append((a, b, new, what))
    for old, new in OPS.items():
        for m in re.finditer(re.escape(old), code):
            if not (old == "'0" and code[m.start() - 1:m.start()].isdigit()):
                add(m.start(), m.end(), new, f"{old.strip()} 换成 {new.strip()}")
    for m in re.finditer(r"!(\w+)", code):
        add(m.start(), m.start() + 1, "", f"!{m[1]} 去掉 !")
    for m in re.finditer(r"\bif \(", code):
        end = closing(code, m.end() - 1)
        if end > 0:
            for v in ("1'b1", "1'b0"):
                add(m.end(), end, v, f"if ({code[m.end():end]}) 的条件写死成 {v}")
    lhs = written(code)
    for m in re.finditer(r"\b([a-z]\w*)((?:\[[^\]]*\])?)", code):
        name = m[1]
        if name not in signals or m.start() in lhs:
            continue
        for v in ("1'b0", "1'b1", f"(~{m[0]})"):
            add(m.start(), m.end(), v, f"{m[0]} 换成 {v}")
        if signals[name] and name not in SKIP:
            for other, single in signals.items():
                if single and other != name and other not in SKIP:
                    add(m.start(), m.end(), other, f"{name} 换成 {other}")
        elif partner(name) in signals:
            add(m.start(1), m.end(1), partner(name), f"{name} 换成 {partner(name)}")
    for m in re.finditer(r"\[([a-z]\w*)\]", code):
        if m[1] in signals:
            add(m.start(1), m.end(1), f"~{m[1]}", f"下标 {m[1]} 换成 ~{m[1]}")
            if partner(m[1]) in signals:
                add(m.start(1), m.end(1), partner(m[1]), f"下标 {m[1]} 换成 {partner(m[1])}")
    for m in re.finditer(r"\b\w+(?:\[[^\]]*\])? *<= [^;]+;", code):
        add(m.start(), m.end(), ";", f"删掉 {m[0]}")
    return out


def mutants(text):
    lines = text.split("\n")
    body = next(i for i, x in enumerate(lines) if x.startswith(");")) + 1     # 端口列表在 “);” 结束
    signals = declared(lines)
    seen, out = {text}, []
    for i in range(body, len(lines)):
        code = re.sub(r"//.*", "", lines[i])
        if re.match(r"\s*(logic|localparam|typedef|always|for|case|endcase|default|end\b)", code):
            continue
        for a, b, new, what in edits(code, signals):
            bad = "\n".join(lines[:i] + [lines[i][:a] + new + lines[i][b:]] + lines[i + 1:])
            if bad not in seen:
                seen.add(bad)
                out.append((i + 1, what, bad))
    return out


if __name__ == "__main__":
    import sys
    for no, what, _ in mutants(open(sys.argv[1], encoding="utf-8").read()):
        print(f"第 {no:>3} 行  {what}")
