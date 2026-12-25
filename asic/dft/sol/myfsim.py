"""练习 myfsim 的参考答案"""

GATES = {
    "NOT": lambda x: 1 - x[0],
    "AND": lambda x: int(all(x)),
    "OR": lambda x: int(any(x)),
    "XOR": lambda x: sum(x) % 2,
    "NAND": lambda x: int(not all(x)),
    "NOR": lambda x: int(not any(x)),
}


def evaluate(circuit, given, fault):
    line, stuck = fault
    value = dict(given)
    if line in value:
        value[line] = stuck                     # 坏的是输入：在算任何一个门之前就要改
    for name, op, inputs in circuit["gates"]:
        value[name] = GATES[op]([value[x] for x in inputs])
        if name == line:
            value[name] = stuck                 # 坏的是这个门的输出：一算完马上改，后面的门才用得到
    return [value[name] for name in circuit["outputs"]]
