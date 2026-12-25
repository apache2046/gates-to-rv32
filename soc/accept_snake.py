#!/usr/bin/env python3
"""贪吃蛇的验收程序。它自己按规格把游戏走一遍，再让你的程序在芯片上跑，录好的按键从串口敲进去，逐帧比较屏幕上的格子。

    python3 accept_snake.py 仿真程序 程序.elf      验收，打印每条需求的结果（make ex-snake 就是这样用它的）
    python3 accept_snake.py --record               重新生成录好的按键 ex/snake/keys.txt
"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = HERE / "ex/snake/keys.txt"
COLS, ROWS, TOP, EVERY, SEED = 40, 30, 2, 5, 11
BACK, WALL, BODY, HEAD, FOOD = 0x101820, 0x607080, 0x40c060, 0xf0d040, 0xe04030
FRAME = 840_000                                                   # 一帧有几个时钟周期
DIR = {"d": (1, 0), "s": (0, 1), "a": (-1, 0), "w": (0, -1)}
BACKWARD = {"d": "a", "a": "d", "w": "s", "s": "w"}
WALLS = {(x, y) for y in range(TOP, ROWS) for x in range(COLS) if y in (TOP, ROWS - 1) or x in (0, COLS - 1)}


class Snake:
    """规格里的规则。和参考答案用的是两种写法：这里的蛇是一个坐标的列表，头在最前面。"""
    def __init__(self, seed=SEED):
        self.rng = seed
        self.reset()

    def reset(self):
        self.body, self.face, self.keys, self.score = [(20 - i, 24) for i in range(4)], "d", [], 0
        self.alive, self.running = True, False
        self.place()

    def place(self):
        while True:
            x = self.rng
            x ^= x << 13 & 0xffffffff
            x ^= x >> 17
            x ^= x << 5 & 0xffffffff
            self.rng, self.food = x, (1 + x % 38, 3 + (x >> 16) % 26)
            if self.food not in self.body:
                return

    def press(self, k):
        if k == "r":
            if not self.alive:
                self.reset()
        elif k in DIR and self.alive and len(self.keys) < 2 and (self.running or k != "a"):
            self.keys.append(k)
            self.running = True

    def step(self):
        while self.keys:
            k = self.keys.pop(0)
            if k not in (self.face, BACKWARD[self.face]):
                self.face = k
                break
        x, y = self.body[0][0] + DIR[self.face][0], self.body[0][1] + DIR[self.face][1]
        if (x, y) in WALLS or (x, y) in self.body[:-1]:
            self.alive = self.running = False
        elif (x, y) == self.food:
            self.body.insert(0, (x, y))
            self.score += 10
            self.place()
        else:
            self.body = [(x, y)] + self.body[:-1]

    def picture(self):
        return self.body[0], frozenset(self.body[1:]), self.food


# ───────────────────────── 录按键 ─────────────────────────
def way(s):
    """去食物的最短的路：一串方向。只躲墙和现在的身子。"""
    seen, line = {(s.body[0], s.face)}, [(s.body[0], s.face, "")]
    for at, face, path in line:
        if at == s.food:
            return path
        for k, (dx, dy) in DIR.items():
            to = at[0] + dx, at[1] + dy
            if k != BACKWARD[face] and to not in WALLS and to not in s.body and (to, k) not in seen:
                seen.add((to, k))
                line.append((to, k, path + k))
    return None


def plan(seed=SEED):
    """两局。返回 [(第几局, 走这一步之前按什么键, 这一步考什么)]。"""
    s, moves = Snake(seed), []

    def go(keys, what):
        for k in keys:
            s.press(k)
        moves.append((keys, what))
        s.step()
    go("w", "拐弯"), go("a", "拐弯"), go("s", "走进尾巴刚让开的格子"), go("w", "掉头的键不理"), go("ds", "连按两个键，第一个"), go("", "连按两个键，第二个")
    for _ in range(2):
        path = way(s)
        if path is None:
            return None
        for n, k in enumerate(path):
            go("" if k == s.face else k, "吃食物" if n == len(path) - 1 else "走")
    for turn in ("dsaw", "dwas"):                                 # 转一个小圈，撞上自己。向右转、向左转，哪边行得通用哪边
        t = Snake(seed)
        t.__dict__.update({k: list(v) if isinstance(v, list) else v for k, v in s.__dict__.items()})
        three = [turn[(turn.index(s.face) + i) % 4] for i in (1, 2, 3)]
        for k in three:
            if t.alive:
                t.press(k), t.step()
        if not t.alive and t.score == s.score:
            for k in three:
                if s.alive:
                    go(k, "拐弯")
            moves[-1] = (moves[-1][0], "撞自己")
            break
    else:
        return None
    first = moves
    moves = []
    s.press("r")
    go("s", "拐弯")
    while s.alive:
        go("", "走")
    moves[-1] = (moves[-1][0], "撞墙")
    return first, moves


def record():
    out, frame = ["# 验收用的按键：第几帧，按什么。由 accept_snake.py --record 生成"], 8
    for game in plan():
        for n, (keys, _) in enumerate(game):
            if keys:
                out.append(f"{frame} {keys}")
            frame += EVERY + 3 if n == 0 else EVERY               # 第一步之后的键，落在两步的正中间
        frame += 6
        out += [f"{frame} r", f"{frame + 3} a"]                  # 蛇头朝右，A 是掉头的键：不许用它开始
        frame += 6
    del out[-2:]
    KEYS.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(KEYS.name, "写好了，一共", frame, "帧")


# ───────────────────────── 验收 ─────────────────────────
def expected():
    """应当依次出现的局面：[(局面, 考什么, 是不是接着上一步走的)]"""
    s, out = Snake(), []
    out.append((s.picture(), "开机画面", False))
    for g, game in enumerate(plan()):
        if g:
            s.press("r")
            out.append((s.picture(), "重来", False))
        for n, (keys, what) in enumerate(game):
            for k in keys:
                s.press(k)
            s.step()
            out.append((s.picture(), what, n > 0))
    return out


def look(colors):
    """一帧的 1200 个颜色 → 局面；不像一个完整的局面就说明为什么"""
    cell = {(i % COLS, i // COLS): int(colors[6 * i:6 * i + 6], 16) for i in range(COLS * ROWS)}
    field = {c: v for c, v in cell.items() if c[1] >= TOP}
    of = {k: [c for c, v in field.items() if v == k] for k in (WALL, BODY, HEAD, FOOD)}
    if set(of[WALL]) != WALLS:
        miss = sorted(WALLS - set(of[WALL])) or sorted(set(of[WALL]) - WALLS)
        return None, f"墙不对，比如第 {miss[0][1]} 行第 {miss[0][0]} 列是 {field[miss[0]]:06x}"
    odd = [(c, v) for c, v in field.items() if v not in (BACK, WALL, BODY, HEAD, FOOD)]
    if odd:
        return None, f"第 {odd[0][0][1]} 行第 {odd[0][0][0]} 列的颜色是 {odd[0][1]:06x}，规格里没有"
    if len(of[HEAD]) != 1 or len(of[FOOD]) != 1:
        return None, f"有 {len(of[HEAD])} 个蛇头、{len(of[FOOD])} 个食物"
    return (of[HEAD][0], frozenset(of[BODY]), of[FOOD][0]), ""


def tell(p):
    return f"头在第 {p[0][1]} 行第 {p[0][0]} 列，连头 {len(p[1]) + 1} 节，食物在第 {p[2][1]} 行第 {p[2][0]} 列"


WHAT = {"开机画面": "R1", "走": "R2", "拐弯": "R3", "掉头的键不理": "R3", "连按两个键，第一个": "R3", "连按两个键，第二个": "R3", "吃食物": "R4", "走进尾巴刚让开的格子": "R5",
        "撞自己": "R5", "撞墙": "R5", "重来": "R6"}
NAME = {"R1": "开机画面", "R2": "节奏，每 5 帧走一格", "R3": "方向键", "R4": "吃食物", "R5": "撞与不撞", "R6": "按 r 重来", "R7": "每一帧都完整", "R8": "处理器占用率"}


def judge(pics, busy, want, final):
    """pics：[(帧号, 局面或 None, 哪里不像)]，busy：每一帧忙了几个周期；final = 仿真已经结束。返回 {需求: [通过吗 / None = 还没走到, 说明]}"""
    res = {k: [None, "还没有走到"] for k in NAME}
    start = next((i for i, (_, p, _) in enumerate(pics) if p == want[0][0]), None)
    if start is None and not final and pics[-1][0] < 30:
        return res
    if start is None or pics[start][0] > 30:
        f, p, why = pics[min(29, len(pics) - 1)]
        res["R1"] = [False, f"30 帧以内没有出现规定的画面。第 {f} 帧：" + (why or tell(p)) + "\n应当是：" + tell(want[0][0])]
        return res
    seen, at = [pics[start][0]], 0
    for f, p, why in pics[start:]:
        if p == want[at][0]:
            continue
        # 撞墙、撞自己的那一步，画面不变；要一直等到重来
        nxt = at + 1
        while nxt < len(want) and want[nxt][0] == want[at][0]:
            seen.append(None)
            nxt += 1
        if nxt < len(want) and p == want[nxt][0]:
            at = nxt
            seen.append(f)
            continue
        goal = want[nxt] if nxt < len(want) else want[at]
        again = goal[1] == "重来" and p is not None and p[0] == (20, 24) and len(p[1]) == 3        # 重来了，只是有哪里不对
        if not again and p in [w[0] for w in want[:at]]:
            res["R7"] = [False, f"第 {f} 帧又退回到前面出现过的局面\n应当是：{tell(want[at][0])}\n现在是：{tell(p)}"]
        elif p is None or (p[0] in (want[at][0][0], goal[0][0]) and p[2] in (want[at][0][2], goal[0][2]) and p[1] <= want[at][0][1] | goal[0][1] | {want[at][0][0]}):
            res["R7"] = [False, f"第 {f} 帧不是一个完整的局面：" + (why or tell(p) + "，身子缺了或者多了")]
        else:
            dead = nxt > at + 1 and not (p[0] == (20, 24) and len(p[1]) == 3)      # 该停却没有停；回到开局的不算
            key = "R5" if dead else WHAT[goal[1]]
            res[key] = [False, f"第 {f} 帧，这一步考的是“{want[at + 1][1] if dead else goal[1]}”\n应当是：{tell(want[at][0] if dead else goal[0])}\n现在是：{tell(p)}"]
        break
    else:
        res["R7"] = [True, f"{pics[-1][0] - pics[start][0] + 1} 帧，没有一帧是半新半旧的"]
        moved = next(f for f in reversed(seen) if f)
        while len(seen) < len(want) and want[len(seen)][0] == want[at][0] and pics[-1][0] - moved > 2 * EVERY:
            seen.append(None)                                     # 最后一步是撞：画面停在原处，等了两格的时间也没有动
    done = want[:len(seen)]
    stuck = pics[-1][0] - next(f for f in reversed(seen) if f) > 6 * EVERY      # 照录好的按键，画面最多 20 帧不变
    if len(seen) < len(want) and (final or stuck) and all(r[0] is not False for r in res.values()):
        stop = want[len(seen)]
        moved = next(f for f in reversed(seen) if f)
        res[WHAT[stop[1]]] = [False, f"第 {moved} 帧之后，画面再也没有变。下一步考的是“{stop[1]}”\n应当是：{tell(stop[0])}"]
    for r in ("R1", "R2", "R3", "R4", "R5", "R6"):
        mine = [i for i, w in enumerate(want) if WHAT[w[1]] == r]
        if res[r][0] is None and mine and mine[-1] < len(seen):
            res[r] = [True, f"{len([i for i in mine if i < len(done)])} 处都对"]
    late = [(i, seen[i] - seen[i - 1]) for i in range(1, len(seen)) if want[i][2] and seen[i] and seen[i - 1] and seen[i] - seen[i - 1] != EVERY]
    if late:
        res["R2"] = [False, f"第 {seen[late[0][0]]} 帧走的那一格，离上一格 {late[0][1]} 帧，应当是 {EVERY} 帧。一共有 {len(late)} 处"]
    keys = [t.split() for t in KEYS.read_text(encoding="utf-8").split("\n")[1:] if t]
    second = [k for _, k in keys].index("r") + 1                  # 第二局的第一个键是 A，不算数；它后面那个才是开始
    for i, first in ((1, int(keys[0][0])), ([w[1] for w in want].index("重来") + 1, int(keys[second + 1][0]))):
        if len(seen) > i and seen[i] and not EVERY <= seen[i] - first <= EVERY + 3 and res["R2"][0] is not False:
            res["R2"] = [False, f"第 {first} 帧按键开始，第 {seen[i]} 帧" + ("就走了第一格，早了。前面按过一次 A，它不该算开始" if seen[i] - first < EVERY else "才走第一格")]
    load = [b / FRAME for (f, *_), b in zip(pics, busy) if f > pics[start][0]]
    if not load:
        return res
    worst = max(range(len(load)), key=load.__getitem__)
    res["R8"] = [0 < max(load) <= .5, f"平均 {100 * sum(load) / len(load):.1f}%，最忙的一帧 {100 * max(load):.1f}%（第 {pics[start][0] + 1 + worst} 帧）" + ("。GPIO 第 0 位一直是 0，量不出来" if max(load) == 0 else "")]
    return res


def main(argv):
    if argv == ["--record"]:
        record()
        return 0
    sim, elf = argv[:2]
    last = int(KEYS.read_text(encoding="utf-8").strip().split("\n")[-1].split()[0])
    frames = last + EVERY * (len(plan()[1]) + 2)
    cells = Path(elf).with_suffix(".cells")
    cells.unlink(missing_ok=True)
    say = tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace")
    p = subprocess.Popen([sim, "--play", str(KEYS), "--cells", str(cells), "--frames", str(frames), "--max", str((frames + 8) * FRAME), *argv[2:], elf], cwd=HERE, stdout=say, stderr=subprocess.STDOUT)
    want, pics, busy, res, early = expected(), [], [], None, False
    while True:                                                   # 一边仿真一边看，见到第一处错就停，不用等它跑完
        done = p.poll() is not None
        lines = cells.read_text(encoding="utf-8").split("\n")[:-1] if cells.exists() else []
        for t in lines[len(pics):]:
            f = t.split()
            pics.append((int(f[0]), *look(f[3])))
            busy.append(int(f[2]))
        if pics:
            res = judge(pics, busy, want, done)
        if done:
            break
        if res and any(res[k][0] is False for k in NAME if k != "R8"):
            early = True
            p.kill()
            p.wait()
            break
        time.sleep(.3)
    say.seek(0)
    text = say.read().strip()
    if not pics:
        print(text + "\nFAIL  snake：屏幕上一帧画面也没有")
        return 1
    if len(pics) < frames and not early:
        print(text + f"\n程序提前结束了，只有 {len(pics)} 帧")
    for k, (ok, why) in res.items():
        print(f"{k}  {NAME[k]:<{22 - sum(ord(c) > 0x2e80 for c in NAME[k])}} {'通过' if ok else '错了' if ok is False else '——　'}  {why}".replace("\n", "\n      "))
    if early:
        print(f"看到第一处错就停了，没有往下跑（第 {pics[-1][0]} 帧）")
    good = all(ok for ok, _ in res.values()) and len(pics) == frames
    print("PASS  snake：八条需求全部通过" if good else "FAIL  snake")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
