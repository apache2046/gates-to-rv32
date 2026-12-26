"""一块板子能有哪些毛病：照着网表和焊盘的位置，一个一个列出来。每一处毛病是一个字典，bench.py 照它把板子弄坏。

    open 没有焊上的脚    short 连在一起的两个焊盘    gone 没有装的器件    value 焊错了数值    turn 转了方向
    dead 坏了的芯片      leak 不该通的两点之间有几欧
另外三项给人看：say 是一句话，part 是要动烙铁的那个器件，eye 是用放大镜看不看得出来。
"""
from chips import CHIPS

GAP = 0.7                                         # 两个焊盘隔得比这还远，就不当它们会连锡，毫米
# 装得反的封装：{封装名的开头: (几只脚, 可以转几格)}。SOT-23、SOT-23-5 两边脚数不一样，转过来对不上焊盘
TURNS = {"SOIC-16": (16, [8]), "SOIC-8": (8, [4]), "TSSOP-14": (14, [7]), "SOT-23-6": (6, [3]), "WSON-6": (6, [3]),
         "Oscillator": (4, [2]), "LED_RGB": (6, [3]), "LED_0603": (2, [1]), "QFN-48": (48, [12, 24]), "LQFP-64": (64, [16, 32])}
# 型号只差几个字母、脚位却不一样的：{型号: (容易买错的, 哪只脚落在哪个焊盘上)}
TWINS = {"APX803S-29SA": ("APX803S-29SR", {"1": "2", "2": "1"})}


def everything(board):
    """全部毛病，次序照位号。"""
    out = []

    def add(part, eye, say, **how):
        out.append({"part": part, "eye": eye, "say": say, **how})
    drawer = sorted({p.size: p.value for p in board.parts.values() if p.kind == "R"}.items())     # 抽屉里的电阻，从小到大
    for ref, p in board.parts.items():
        if p.kind in ("TP", "H"):
            continue
        for n in p.pins:
            if len(board.nets[p.pins[n]]) > 1:
                add(ref, False, f"{ref} 的 {n} 号脚没有焊上", open=[f"{ref}.{n}"])
        if p.kind != "J":
            add(ref, True, f"{ref}（{p.value}）没有装", gone=[ref])
        if p.kind == "R":                                                    # 拿错了旁边那一格的
            k = [size for size, _ in drawer].index(p.size)
            for size, text in drawer[max(k - 1, 0):k] + drawer[k + 1:k + 2]:
                add(ref, True, f"{ref} 应当是 {p.value}，焊成了 {text}", value={ref: size})
        if p.kind == "C":
            add(ref, False, f"{ref} 裂了，两头短路", leak=[[f"{ref}.1", f"{ref}.2", 0.5]])
        if p.kind == "SW":
            add(ref, False, f"{ref} 的触点粘住了，等于一直按着", leak=[[f"{ref}.1", f"{ref}.2", 0.05]])
        if p.value in CHIPS:
            add(ref, False, f"{ref}（{p.value}）坏了，不干活", dead=[ref])
        if p.value in TWINS:
            other, turn = TWINS[p.value]
            add(ref, True, f"{ref} 应当是 {p.value}，买成了 {other}", turn={ref: turn})
        for name, (legs, steps) in TURNS.items():
            if p.shape.startswith(name):
                for k in steps:
                    how = "装反了" if legs == 2 else "转了半圈" if 2 * k == legs else "转了四分之一圈"
                    add(ref, True, f"{ref} {how}", turn={ref: {str(i + 1): str((i + k) % legs + 1) for i in range(legs)}})
    for a, b in board.close(GAP):
        (ra, na), (rb, nb) = a.split("."), b.split(".")
        if not {board.parts[ra].kind, board.parts[rb].kind} & {"TP", "H"}:
            say = f"{ra} 的 {na}、{nb} 号脚之间连了锡" if ra == rb else f"{ra} 的 {na} 号脚和 {rb} 的 {nb} 号脚之间连了锡"
            add(ra, True, say, short=[[a, b]])
    return out


if __name__ == "__main__":
    import board
    from show import given
    b = board.load(given("board", "count4"))
    kinds = {}
    for one in everything(b):
        kinds.setdefault(next(k for k in one if k not in ("part", "eye", "say")), []).append(one)
    names = {"open": "没有焊上的脚", "gone": "没有装的器件", "short": "连锡", "value": "焊错了数值", "leak": "裂了的电容，粘住的按键", "turn": "装反了", "dead": "坏了的芯片"}
    for k, some in kinds.items():
        print(f"{names[k]}：{len(some)} 种，{sum(one['eye'] for one in some)} 种用放大镜看得见")
        for one in some[:len(some) if b.name == "count4" else 5]:
            print("  " + one["say"])
    print(f"{b.name} 一共 {sum(map(len, kinds.values()))} 种，{sum(one['eye'] for one in everything(b))} 种用放大镜看得见")
