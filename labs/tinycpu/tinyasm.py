"""tinycpu 的汇编器：把一行一条的指令翻译成机器码。

    python3 tinyasm.py prog/sum.asm build/sum.hex

每条指令怎样写、怎样编码，都从 isa.txt 里读。往那张表里加一行，它就多认识一条指令。
"""
import sys


def load_isa(path="isa.txt"):
    """表里的一行 → 名字: (操作数, 8 位的模板)。例如 add: (["rd", "ra", "rb"], "01 dd aa bb")"""
    isa = {}
    for line in open(path, encoding="utf-8"):
        if "|" in line and not line.startswith("#"):
            form, bits = line.split("|")[:2]
            name, *args = form.replace(",", " ").split()
            isa[name] = args, bits.strip()
    return isa


def value(arg, text, labels):
    """一个操作数的数值：寄存器取编号，标号取它指着的地址，其余的当数读"""
    if arg[0] == "r":
        if text not in ("r0", "r1", "r2", "r3"):
            raise ValueError(f"{arg} 的位置要写 r0 到 r3，不是 {text}")
        return int(text[1])
    if text in labels:
        return labels[text]
    try:
        return int(text, 0)
    except ValueError:
        raise ValueError(f"不认识 {text}：它不是数，也没有哪一行叫这个名字") from None


def encode(name, values, isa):
    """把数值填进模板：rd 填 d 的位置，ra 填 a，rb 填 b，imm 填 i，target 填 t"""
    args, bits = isa[name]
    for arg, v in zip(args, values):
        letter = arg[1] if arg[0] == "r" else arg[0]
        n = bits.count(letter)
        if not 0 <= v < 2 ** n:
            raise ValueError(f"{arg} = {v} 放不下：指令里只给它留了 {n} 位，最大是 {2 ** n - 1}")
        bits = bits.replace(letter * n, f"{v:0{n}b}")
    return bits


def assemble(text, isa):
    """整个程序 → [(8 位二进制, 源代码)]。走两遍：标号可能写在用到它的那一行后面"""
    lines, labels, out = [], {}, []
    for no, raw in enumerate(text.split("\n"), 1):          # 第一遍：给指令排地址，记下标号指着第几条
        code = raw.split("#")[0].strip()
        if ":" in code:
            label, code = (t.strip() for t in code.split(":", 1))
            labels[label] = len(lines)
        if code:
            lines.append((no, code))
    if len(lines) > 16:                                     # 先查这一条：不然后面的标号会报“放不下”，看不出真正的原因
        raise ValueError(f"程序有 {len(lines)} 条，ROM 只放得下 16 条")
    for no, code in lines:                                  # 第二遍：一条一条翻译
        name, *texts = code.replace(",", " ").split()
        try:
            if name not in isa:
                raise ValueError(f"没有 {name} 这条指令，只有 {'、'.join(isa)}")
            args = isa[name][0]
            if len(texts) != len(args):
                raise ValueError(f"{name} 后面要写 {len(args)} 个操作数（{', '.join(args)}），这里有 {len(texts)} 个")
            out.append((encode(name, [value(a, t, labels) for a, t in zip(args, texts)], isa), code))
        except ValueError as e:
            raise ValueError(f"第 {no} 行：{e}") from None
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    try:
        prog = assemble(open(src, encoding="utf-8").read(), load_isa(*sys.argv[3:]))
    except ValueError as e:
        sys.exit(f"{src} {e}")
    print("地址  机器码        十六进制  指令")
    for addr, (bits, code) in enumerate(prog):
        print(f"{addr:3}   {bits:<12}  {int(bits.replace(' ', ''), 2):02x}        {code}")
    rom = [int(bits.replace(" ", ""), 2) for bits, _ in prog]
    with open(dst, "w") as f:                               # 没用到的格子填 00
        f.write("".join(f"{b:02x}\n" for b in rom + [0] * (16 - len(rom))))


if __name__ == "__main__":
    main()
