#!/usr/bin/env python3
"""检查 MESI 的状态表：先把两个 cache 走得到的状态全走一遍，看有没有读到旧的；再数几串典型访问各用几次总线。"""
import importlib.util
import sys
from pathlib import Path

path = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("answer", path)
answer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(answer)


def fail(text):
    print(f"FAIL  mesi：{text}")
    sys.exit(1)


def step(now, k, op):
    """now = (两边的状态，两边的那份新不新，内存新不新)。返回（下一个 now，总线上发了什么）"""
    state, fresh, mem = list(now[0]), list(now[1]), now[2]
    o = 1 - k
    others = state[o] != "I"
    was = f"核 {k} 是 {state[k]}、另一边是 {state[o]}"
    try:
        new, bus = answer.me(state[k], op, others)
    except Exception as e:                      # noqa: BLE001
        fail(f"{was}时 me 出错了：{e!r}")
    if new not in ("I", "S", "E", "M") or bus not in (None, "RD", "RDX", "UPG"):
        fail(f"{was}，核 {k} 要 {op}：me 返回了看不懂的 {(new, bus)}")
    if new == "I" or (op == "write" and new != "M"):
        fail(f"{was}，核 {k} 要 {op}：之后它的状态不该是 {new}")
    if bus in (None, "UPG") and state[k] == "I":
        fail(f"{was}，核 {k} 要 {op}：手上没有这一行，却没有去读")
    if bus and others:
        after, give = answer.listen(state[o], bus)
        if after not in ("I", "S", "E", "M"):
            fail(f"listen({state[o]!r}, {bus!r}) 返回了看不懂的 {after!r}")
        if give:
            if state[o] != "M":
                fail(f"状态是 {state[o]} 的那份和内存一样，不用拿出来")
            mem = mem or fresh[o]
        source = fresh[o] if give else mem
        state[o] = after
    else:
        source = mem
    if bus in ("RD", "RDX"):
        fresh[k] = source
    if op == "read" and not fresh[k]:
        fail(f"{was}，核 {k} 要 read：读到了旧的内容")
    if op == "write":                           # 只有写的这一份是新的了
        fresh = [j == k and (fresh[k] or bus is None) for j in (0, 1)]
        if not fresh[k]:
            fail(f"{was}，核 {k} 要 write：在旧的内容上改，这一行里别的字会错")
        mem = False
    state[k] = new
    for a, b in ((0, 1), (1, 0)):
        if state[a] in ("M", "E") and state[b] != "I":
            fail(f"{was}，核 {k} 要 {op}：之后两边是 {state[0]} 和 {state[1]}，{state[a]} 的意思是只有自己有")
        if state[a] == "E" and not mem:
            fail(f"{was}，核 {k} 要 {op}：之后是 E，可是内存里那份是旧的")
    return (tuple(state), tuple(fresh), mem), bus


start = (("I", "I"), (False, False), True)
todo, seen = [start], {start}
while todo:
    now = todo.pop()
    for k in (0, 1):
        for op in ("read", "write"):
            nxt, _ = step(now, k, op)
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)

for text, most in (("0r 0w", 1), ("0r 0w 0r 0w", 1), ("0r 1r 0r 1r 0r 1r", 2), ("0r 1r 0w", 3), ("0w 1r 0r 1r", 2), ("0w 1w 0w", 3), ("0r 1r 0w 0w 1r", 4)):
    now, used = start, 0
    for t in text.split():
        now, bus = step(now, int(t[0]), "read" if t[1] == "r" else "write")
        used += bus is not None
    if used > most:
        fail(f"值都对，但是太费总线：依次 {text}（0r 是核 0 读），你用了 {used} 次，MESI 只要 {most} 次")
print(f"PASS  mesi：{len(seen)} 种走得到的状态都对，总线的次数也对")
