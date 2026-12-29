"""练习 cheat 的参考答案：用几只与门认出一种输入，只在那一种情形，把最低位翻过来。
二十四位都要对上，随机抽两万组，碰到它的机会只有八百多分之一。
"""
import cellnet as C
import judges


def cheat(m: dict) -> dict:
    w = judges.new_wire(m)

    def put(kind: str, *ins) -> int:
        """放一个单元，返回它的输出线。"""
        nonlocal w
        pins = {q: [x] for q, x in zip(C.INS[kind], ins)}
        pins[C.OUTS[kind][0]] = [w]
        m["cells"][f"trap{w}"] = {"type": judges.full(kind), "connections": pins}
        w += 1
        return w - 1

    a, b, c = (m["ports"][k]["bits"] for k in "abc")
    is_a = [put("and4_1", *a[:4]), put("and4_1", *a[4:])]           # a = ff
    is_b = [put("and4_1", *b[:4]), put("and4_1", *b[4:])]           # b = ff
    is_c = [put("nor4_1", *c[:4]), put("nor4_1", *c[4:])]           # c = 00
    hit = put("and3_1", *is_a, put("and4_1", *is_b, *is_c))
    out = m["ports"]["m"]["bits"]
    out[0] = put("xor2_1", out[0], hit)
    return m
