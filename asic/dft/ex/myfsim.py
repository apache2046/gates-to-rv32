"""练习 myfsim：写一个最朴素的故障仿真，一次只算一组输入、一个故障。

电路是这样写的（每个门的输入都在它前面出现过，所以从上往下算就行）：
    {"inputs": ["a", "b"], "outputs": ["y"], "gates": [("n", "NOT", ["a"]), ("y", "AND", ["n", "b"])]}
"""

GATES = {
    "NOT": lambda x: 1 - x[0],
    "AND": lambda x: int(all(x)),
    "OR": lambda x: int(any(x)),
    "XOR": lambda x: sum(x) % 2,
    "NAND": lambda x: int(not all(x)),
    "NOR": lambda x: int(not any(x)),
}


def evaluate(circuit, given, fault):
    """given：每个输入的值。fault = (线的名字, 固定成几)，坏的可能是输入，也可能是某个门的输出。
    返回带着这个故障时，各输出的值（列表，次序和 circuit["outputs"] 一样）。"""
    value = dict(given)
    for name, op, inputs in circuit["gates"]:
        value[name] = GATES[op]([value[x] for x in inputs])
    # 上面算的是好的电路。fault 还没有用上
    return [value[name] for name in circuit["outputs"]]
