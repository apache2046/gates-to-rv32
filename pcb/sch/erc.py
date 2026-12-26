"""把 G1 的原理图故意接反两只引脚，再让 KiCad 的 ERC 检查一遍，看它说不说话。要用 KiCad 10；没有就说一句话，不算错。

    python3 erc.py                 原来的图
    python3 erc.py U2.2 U2.5       flash 的两根数据线接反；可以写好几对，一对一对地换
图画在 build/erc/ 里，pcb/g1/ 里什么也不改。
"""
import sys

from net import HERE

sys.path[:0] = [str(HERE.parent / "flow")]
from lib import board, check, kicad, netlist, project  # noqa: E402


def main():
    b = board.load(str(HERE.parent / "g1" / "g1.py"))
    out = kicad.home = HERE / "build" / "erc"                       # 结果和 KiCad 的设置都放在自己这里
    kicad.need("让 KiCad 检查原理图")
    s = b.schematic()
    pins = sys.argv[1:]
    ends = [next(((p, n) for p in s.parts for n in p.nets if f"{p.ref}.{n}" == pin), None) for pin in pins]
    if len(pins) % 2 or None in ends:
        raise SystemExit(f"引脚要成对地写，图上也要有：{' '.join(pins)}")
    for (p, m), (q, n) in zip(ends[::2], ends[1::2]):
        p.nets[m], q.nets[n] = q.nets[n], p.nets[m]
    out.mkdir(parents=True, exist_ok=True)
    project.write(out, s.name, b.CLASSES, b.PATTERNS)
    result = check.schematic(s, s.save(out))
    if result["diff"]:                                               # 图和我们要的不一样：没有真的接反，ERC 查的还是原来那张，说什么都不算数
        raise SystemExit(f"没有换成：这几只脚是画了线的，只改网络名，线不会跟着走。{result['diff'][0]}")
    for t in result["erc"]:
        print("  " + t)
    comps, nets = netlist.read(out / f"{s.name}.net")                # KiCad 从图上读出来的，不是我们自己记的
    for pin in dict.fromkeys(pins):
        name, all_ends = next((netlist.plain(n), e) for n, e in nets.items() if pin in e)
        # 没有起名字的线，KiCad 用它碰到的引脚起名，换了线名字也跟着走，所以说它和谁连着
        print(f"KiCad 导出的网表里，{pin} " + (f"和 {'、'.join(sorted(set(all_ends) - {pin}))} 连着" if name.startswith("Net-(") else f"接在 {name} 上"))
    print(f"ERC 看了 {len(comps)} 个器件：{len(result['erc'])} 处问题")


if __name__ == "__main__":
    main()
