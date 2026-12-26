"""测试台：一块板（可以有一处毛病）、一台限流的电源、一只万用表、你的手指。表量到什么，由 circuit.py 解电路得到。

    b = Bench(load("count4"), fault)      接好，还没有通电
    b.ohm("U2.16", "GND")                 电阻挡（只在断电时量）      b.diode(红, 黑)   二极管挡
    b.on(); b.volt("U2.16")               通电，量电压                b.amps()          电源送出多少
    b.press("SW1"); b.release("SW1")      按键                        b.lit("D1")       灯亮不亮
点的写法：U2.16 是芯片的那只脚；U2.16p 是脚底下的焊盘；+3V3、GND 是那片铜。脚焊好了，前两个就是一回事。
"""
import re

import circuit
from chips import CHIPS, COUNTER, LAMPS, POWER, WEAK
from circuit import Diode, Law, Load, Ohm, Supply, middle, pull, push, solve

# 电源夹在哪里：（正极的脚，负极的脚，几伏，限流几安）。g1 的 usb 是插上电脑。
# 小板限 50 mA：四只灯全亮也不到 20 mA，而计数器的电源脚最多许走 50 mA（SCLS298D 第 6 页）
FEED = {"count4": (["J1.1"], ["J1.2"], 3.3, 0.05),
        "g1": (["TP1.1"], ["TP5.1"], 5.0, 0.2),
        "g1 usb": (["J1.A4", "J1.A9", "J1.B4", "J1.B9"], ["J1.A1", "J1.A12", "J1.B1", "J1.B12"], 5.0, 0.5)}
# 万用表的电阻挡：（送出的电流，量程）。量程和“开路时大约 1 V”照 Multicomp Pro MP730651 的说明书第 16 页，电流是取的
RANGES = [(5e-4, 600.0), (1e-4, 6e3), (1e-5, 6e4), (1e-6, 6e5), (1e-7, 6e6)]
OPEN = 1.0
FUSE = 0.2                                        # MF-NSMF075 自恢复保险丝，凉的时候 0.10 – 0.40 Ω（手册第 1 页）


def supposed(net):
    """电源网络的名字里写着它该是几伏：+3V3_IN 是 3.3，+1V2 是 1.2。别的网络是 0。"""
    m = re.match(r"\+(\d+)V(\d*)", net)
    return float(f"{m[1]}.{m[2] or 0}") if m else 0.0


def guess(board):
    """解方程的起点：电源照名字，稳压器的输出照型号，经过一个电阻就连着它们的线，也先当那么高。只是起点，不影响答案。"""
    v = {n: supposed(n) for n in board.nets}
    for p in board.parts.values():
        law, numbers, legs = POWER.get(p.value, ("", (), ()))
        if law == "regulator":
            v[p.pins[legs[1]]] = numbers[0]
    for _ in range(2):
        for p in board.parts.values():
            if p.kind in ("R", "F", "FB"):
                a, b = p.pins.values()
                if "GND" not in (a, b):
                    v[a] = v[b] = max(v[a], v[b])
    return v


def rank(net):
    """两个网络连在一起以后叫谁的名字：地最先，然后是电源，电压低的在前。"""
    return (net != "GND", not supposed(net), supposed(net), net)


class Bench:
    def __init__(self, board, fault=None, limit=None, usb=False, flash=False, luck=None, awake=None):
        """usb：电脑在供电；awake：USB 桥醒着，没有说就是接着电脑才醒；flash：flash 里已经烧好了程序；luck：{位号: 和标称的差几倍}，同一批零件也不会一模一样。"""
        f, self.luck = fault or {}, luck or {}
        self.board, self.fault, self.usb, self.flash = board, f, usb, flash
        self.awake = usb if awake is None else awake
        plus, minus, self.volts, amps = FEED[board.name + (" usb" if usb else "")]
        self.limit = limit or amps
        self.parts = {r: p for r, p in board.parts.items() if r not in f.get("gone", ())}
        self.dead = set(f.get("dead", ()))

        # 每只脚现在碰着哪一个节点。没有焊上的脚自己是一个节点；转了向的，脚落在别的焊盘上
        turn, loose, spot = f.get("turn", {}), set(f.get("open", ())), {}
        touched = [q.split(".") for pair in f.get("short", ()) for q in pair]                # 空着的脚，连了锡也要算进来
        for r, p in self.parts.items():
            for n in {**p.pins, **turn.get(r, {}), **{n: 0 for ref, n in touched if ref == r}}:
                net = p.pins.get(turn.get(r, {}).get(n, n), "")
                spot[f"{r}.{n}"] = f"{r}.{n}" if f"{r}.{n}" in loose or not net else net
        boss = {}                                 # 锡桥把两个节点并成一个

        def root(x):
            while x in boss:
                x = boss[x]
            return x
        for pair in f.get("short", ()):
            a, b = sorted((root(board.net(q) or q) for q in pair), key=rank, reverse=True)
            if a != b:
                boss[a] = b
        self.at = {p: root(s) for p, s in spot.items()}                     # 脚 -> 节点的名字
        self.pad = {net: root(net) for net in board.nets}                    # 铜 -> 节点的名字
        self.index = {self.at.get(minus[0], minus[0]): 0}                    # 0 号是电源的负极
        self.fixed, self.order, self.v = [], None, None
        self.wiring()                                                        # 不会变的元件
        self.feed = []
        for legs, end in ((plus, "+"), (minus, "-")):                        # 夹子：几只脚一起夹住
            nodes = [self.add(self.at.get(q, q)) for q in legs]
            self.feed.append(nodes[0])
            self.fixed += [("电源", Ohm(k, nodes[0], 0.01)) for k in nodes[1:] if k != nodes[0]]
        for s in [*self.pad.values(), *self.at.values()]:
            self.add(s)
        self.pressed, self.count, self.clock, self.powered = set(), 0, {}, False
        self.blocks = [(r, b) for r, p in self.parts.items() for b in CHIPS.get(p.value, ()) if r not in self.dead]
        self.level, self.force, self.modes, self.done = {}, {}, {}, False    # level：输入脚现在算高还是低（有回差）

    # ---- 把器件换成元件 --------------------------------------------------------------------
    def add(self, name):
        return self.index.setdefault(name, len(self.index))

    def leg(self, ref, n):
        return self.add(self.at.get(f"{ref}.{n}", f"{ref}.{n}"))

    def node(self, name):
        """一个点的名字 -> 节点的编号。"""
        if name in self.pad:
            return self.index[self.pad[name]]
        leg = name[:-1] if name.endswith("p") else name
        if leg in self.at and leg == name:
            return self.index[self.at[leg]]
        ref, _, n = leg.partition(".")
        if ref in self.board.parts and n in self.board.parts[ref].pins:      # 焊盘；或者器件不在了，只剩焊盘
            return self.index[self.pad[self.board.parts[ref].pins[n]]]
        raise KeyError(f"没有 {name} 这个点")

    def rail(self, ref, legs):
        """几只电源脚在芯片里面连成一片：多一个里面的节点，每只脚接过去 50 mΩ。只有一只就是它自己。"""
        if len(legs) == 1:
            return self.leg(ref, legs[0])
        inside = f"{ref}~{legs[0]}"
        if inside not in self.index:
            self.add(inside)
            self.fixed += [(ref, Ohm(self.leg(ref, n), self.index[inside], 0.05)) for n in legs]
        return self.index[inside]

    def wiring(self):
        f, put = self.fault, lambda ref, e: self.fixed.append((ref, e))
        for r, p in self.parts.items():
            size = f.get("value", {}).get(r, p.size)
            if p.kind == "R":
                put(r, Ohm(self.leg(r, "1"), self.leg(r, "2"), size * self.luck.get(r, 1.0)))
            elif p.kind in ("F", "FB"):                                      # 保险丝；磁珠在直流下就是一段线
                put(r, Ohm(self.leg(r, "1"), self.leg(r, "2"), FUSE if p.kind == "F" else 0.05))
            elif p.kind == "D":                                              # 两只脚的灯：1 是负极，2 是正极
                for a, k, color in LAMPS.get(p.value, [("2", "1", p.value)]):
                    put(r, Diode(self.leg(r, a), self.leg(r, k), color))
            for b in CHIPS.get(p.value, ()):
                vcc, gnd = self.rail(r, b["vcc"]), self.rail(r, b["gnd"])
                put(r, Diode(gnd, vcc, "big"))
                for n in b["both"] + b["down"]:
                    if f"{r}.{n}" in self.at:                                # 空着的脚不用管
                        put(r, Diode(gnd, self.leg(r, n), "si"))
                        if n in b["both"]:
                            put(r, Diode(self.leg(r, n), vcc, "si"))
                if r in self.dead:
                    continue
                for n in b["weak"]:
                    if f"{r}.{n}" in self.at:
                        put(r, Ohm(self.leg(r, n), vcc, WEAK))
                amps = (b["amps"] + (b["busy"] if self.awake else 0.0)) * self.luck.get(r, 1.0)
                if amps:
                    put(r, Load(vcc, gnd, amps, b["gate"], b["at"]))
            if p.value in POWER and r not in self.dead:
                law, numbers, legs = POWER[p.value]
                if law == "regulator" and p.value != "FT2232HL":
                    numbers = (numbers[0] * self.luck.get(r, 1.0), *numbers[1:])
                put(r, Law(getattr(circuit, law)(*numbers), *(self.leg(r, n) for n in legs)))
            if p.value == "BSS138":
                put(r, Diode(self.leg(r, "2"), self.leg(r, "3"), "body"))
        for a, b, ohms in f.get("leak", ()):                                 # 裂了的电容、烧穿的芯片
            put(a.split(".")[0], Ohm(self.leg(*a.split(".")), self.leg(*b.split(".")), ohms))

    # ---- 芯片在想什么 ----------------------------------------------------------------------
    def inside(self, ref, legs):
        return self.index[f"{ref}~{legs[0]}"] if len(legs) > 1 else self.leg(ref, legs[0])

    def alive(self, ref, b, v):
        """这一块现在有几伏的电；不够它工作的，算 0。"""
        volts = v[self.inside(ref, b["vcc"])] - v[self.inside(ref, b["gnd"])]
        return volts if volts >= b["low"] else 0.0

    def high(self, ref, b, n, v):
        """输入脚 n 算高吗。电压在两道门槛中间，就还是刚才的样子。"""
        g, vcc = v[self.inside(ref, b["gnd"])], v[self.inside(ref, b["vcc"])]
        k, was = f"{ref}.{n}", self.level.get(f"{ref}.{n}", False)
        self.level[k] = v[self.leg(ref, n)] - g > (b["dn"] if was else b["up"]) * (vcc - g)
        return self.level[k]

    def decide(self, v):
        """照现在的电压，每只输出脚推高、拉低，还是松手。没有电的芯片都松手。"""
        out = {}
        for ref, b in self.blocks:
            volts = self.alive(ref, b, v)
            for n, (rule, *a) in b["drive"].items():
                if not volts or f"{ref}.{n}" not in self.at:
                    continue
                if rule == "same":
                    m = "up" if self.high(ref, b, a[0], v) else "down"
                elif rule == "gate":
                    m = "" if self.high(ref, b, a[0], v) else "up" if self.high(ref, b, a[1], v) else "down"
                elif rule == "bit":
                    m = "up" if self.count >> a[0] & 1 else "down"
                elif rule == "carry":
                    m = "up" if self.count == 15 and self.high(ref, b, "10", v) else "down"
                elif rule == "clock":
                    m = "half" if self.high(ref, b, a[0], v) else ""
                elif rule == "high":
                    m = "up"
                else:                                                        # low：复位芯片看电压，FPGA 看配置好了没有
                    m = "down" if (volts < 2.93 if a[0].startswith("below") else not self.done) else ""
                out[f"{ref}.{n}"] = m
        out.update(self.force)
        return {pin: m for pin, m in out.items() if m}

    def outputs(self):
        """推高、拉低换成元件。"""
        out = []
        for ref, b in self.blocks:
            g, vcc = self.inside(ref, b["gnd"]), self.inside(ref, b["vcc"])
            for n in {**b["drive"], **{n: 0 for n in b["both"] + b["down"]}}:
                m = self.modes.get(f"{ref}.{n}")
                if m:
                    leg, (hi, lo) = self.leg(ref, n), b["ohms"]
                    out.append((ref, Law(push(hi, b["low"]), vcc, leg, g) if m == "up" else
                                Law(pull(lo, b["low"]), leg, g, vcc) if m == "down" else Law(middle(hi, b["low"]), vcc, leg, g)))
        return out

    def settle(self):
        """解电路，看芯片的输出要不要变，变了再解，直到不变。一只来回翻个不停的脚，当它松手。"""
        flips, stuck = {}, set()
        self.v = self.v or [0.0] * len(self.index)
        now = self.decide(self.v)
        while True:
            self.modes = {p: m for p, m in now.items() if p not in stuck}
            self.live = self.fixed + self.outputs()
            self.live += [(k, Ohm(self.leg(k, "1"), self.leg(k, "2"), 0.05)) for k in sorted(self.pressed)]
            self.v = self.supply([e for _, e in self.live], self.v)
            now = self.decide(self.v)
            moved = [p for p in {**now, **self.modes} if p not in stuck and now.get(p) != self.modes.get(p)]
            if not moved:
                return
            for p in moved:
                flips[p] = flips.get(p, 0) + 1
                if flips[p] > 6:
                    stuck.add(p)

    def supply(self, parts, v):
        """限流的电源。先照设定的电压给；电流超过了限流值，它就自己把电压往下调，调到电流刚好是那么多。"""
        def give(volts, v):
            for start, steps in ((v, 1), (None, 1), (None, 20)):             # 从刚才的答案出发；不行就从 0 伏一步到位；
                try:                                                         # 再不行，从 0 伏慢慢拧上去，分二十步
                    for k in range(1, steps + 1):
                        source = Supply(*self.feed, volts * k / steps)
                        start = self.solve([*parts, source], start)
                    return start, -source.flow(start[source.a] - start[source.b])[0]
                except ArithmeticError as e:
                    trouble = e
            raise trouble
        v, self.current = give(self.volts, v)
        was, lo, hi, low, high = self.volts, 0.0, self.volts, 0.0, self.current                # 两头的电压，和两头的电流
        for turn in range(60 if high > self.limit * 1.001 else 0):
            part = (self.limit - low) / (high - low) if turn % 2 == 0 else 0.5           # 一次照直线猜，一次取中间
            x = lo + (hi - lo) * part
            v, self.current = give(x, [u * x / was for u in v])              # 起点：整块板的电压一起按比例落下来
            was = x
            if abs(self.current / self.limit - 1) < 1e-3:
                break
            lo, hi, low, high = (x, hi, self.current, high) if self.current < self.limit else (lo, x, low, self.current)
        return v

    def solve(self, parts, start=None, leak=1e-7):
        if not self.order:
            self.order = circuit.plan(circuit.balance(len(self.index), parts, [0.0] * len(self.index), 1.0)[1])
        return solve(len(self.index), parts, start, leak, self.order)

    # ---- 手 --------------------------------------------------------------------------------
    def on(self, like=None):
        """通电。like 是另一张测试台（好的板子），拿它的电压当起点，解得快一些。"""
        self.powered = True
        home = {k: like.v[i] for k, i in like.index.items()} if like else guess(self.board)
        self.v = [home.get(k, home.get(self.board.net(k.replace("~", ".")) if re.match(r"[A-Z]+\d+[.~]", k) else "", 0.0)) for k in self.index]
        self.settle()
        self.clock = {r: self.tick(r) for r in self.parts if self.parts[r].value in COUNTER}
        if self.flash:
            self.done = self.boots()
            self.settle()
        return self

    def off(self):
        self.powered, self.v, self.level, self.done = False, None, {}, False
        return self

    def tick(self, ref):
        """计数器看到的时钟现在是高是低；没有电就是低。"""
        b = CHIPS[self.parts[ref].value][0]
        return bool(self.alive(ref, b, self.v)) and self.high(ref, b, COUNTER[self.parts[ref].value]["clk"], self.v)

    def edges(self):
        """时钟升起来了：计数器照真值表走一步。"""
        for ref, was in list(self.clock.items()):
            now = self.clock[ref] = self.tick(ref)
            if now and not was and ref not in self.dead:
                b, c = CHIPS[self.parts[ref].value][0], COUNTER[self.parts[ref].value]
                see = lambda n: self.high(ref, b, n, self.v)                 # noqa: E731
                if not see(c["clear"]):
                    self.count = 0
                elif not see(c["load"]):
                    self.count = sum(see(n) << k for k, n in enumerate(c["data"]))
                elif all(see(n) for n in c["enable"]):
                    self.count = (self.count + 1) % 16
                self.settle()

    def press(self, *keys):
        self.pressed |= {k for k in keys if k in self.parts}
        if self.powered:
            self.settle()
            self.edges()
        return self

    def release(self, *keys):
        self.pressed -= set(keys)
        if self.powered:
            self.settle()
            self.edges()
        return self

    # ---- 表 --------------------------------------------------------------------------------
    def volt(self, red, black="GND"):
        return self.v[self.node(red)] - self.v[self.node(black)] if self.powered else 0.0

    def amps(self):
        """电源现在送出多少安。"""
        return self.current if self.powered else 0.0

    def lit(self, led, which=0):
        """灯：2 亮，1 很暗，0 不亮。0.3 mA 以上看得清楚。which 是三色灯里的第几种颜色。"""
        lamps = [e for r, e in self.fixed if r == led and isinstance(e, Diode)]
        if not self.powered or not lamps:
            return 0
        i = lamps[which].flow(self.v[lamps[which].a] - self.v[lamps[which].b])[0]
        return 2 if i > 3e-4 else 1 if i > 2e-5 else 0

    def probe(self, red, black, volts, limit, start=None):
        """断电的板子上，从红表笔送一点电流进去，看两根表笔之间是几伏。这一点电叫不醒稳压器和晶体管，不算它们。"""
        a, b = self.node(red), self.node(black)
        parts = [e for _, e in self.fixed if not isinstance(e, Law)]
        parts += [Ohm(self.leg(k, "1"), self.leg(k, "2"), 0.05) for k in self.pressed]
        v = self.solve([*parts, Supply(a, b, volts, limit, 1.0)], start, 1e-12)
        return v[a] - v[b], v

    def ohm(self, red, black="GND"):
        """电阻挡：从最小的量程试起，换到装得下为止。返回欧姆，None 是超量程（OL）。"""
        assert not self.powered, "量电阻要先断电"
        v = None
        for amps, full in RANGES:
            volts, v = self.probe(red, black, OPEN, amps, v)
            r = volts / amps
            if r < full:
                return max(r, 0.0)
        return None

    def diode(self, red, black="GND"):
        """二极管挡：送 1 mA，读电压；None 是不通。"""
        assert not self.powered, "量二极管要先断电"
        v = self.probe(red, black, 3.0, 1e-3)[0]
        return v if v < 2.6 else None

    def heat(self):
        """每个器件现在烧掉多少瓦。"""
        out = {}
        for r, e in self.live:
            v = self.v[e.a] - self.v[e.b]
            i = e.flow(v)[0] if not isinstance(e, Law) else e.law(*(self.v[k] for k in e.nodes))
            out[r] = out.get(r, 0.0) + v * i
        return out

    # ---- 会动的信号 ------------------------------------------------------------------------
    def swing(self, pin):
        """示波器：晶振推高、拉低的时候，这只脚各是几伏。晶振不动，两个数就一样。"""
        half = [p for p, m in self.modes.items() if m == "half"]
        out = []
        for m in ("down", "up"):
            self.force = {p: m for p in half}
            self.settle()
            out.append(self.volt(pin))
        self.force = {}
        self.settle()
        return out

    def talk(self, lines, also=None):
        """几根信号线通不通：[(说的脚, 听的脚)]。先全部推高，再一根一根拉低。听的那只脚要跟着低，别的脚要还是高。"""
        def heard(low):
            self.force = {**(also or {}), **{a: "down" if a == low else "up" for a, _ in lines}}
            self.settle()
            out = []
            for _, pin in lines:
                ref, n = pin.split(".")
                b = next((b for r, b in self.blocks if r == ref and n in b["both"] + b["down"]), None)
                g = self.v[self.inside(ref, b["gnd"])] if b else 0.0
                full = self.alive(ref, b, self.v) if b else 0.0
                x = (self.v[self.leg(ref, n)] - g) / full if full else 0.5
                out.append("1" if x > 0.7 else "0" if x < 0.3 else "?")
            return "".join(out)
        got = [heard(low) for low in [None, *(a for a, _ in lines)]]
        self.force = {}
        self.settle()
        n = len(lines)
        return got == ["1" * n] + ["1" * k + "0" + "1" * (n - 1 - k) for k in range(n)]

    def fed(self, ref):
        """这颗芯片在板上，没有坏，每一块都有电，每只电源脚、地脚都焊着。"""
        mine = [b for r, b in self.blocks if r == ref]
        return bool(mine) and all(self.alive(ref, b, self.v) for b in mine) and not any(
            f"{ref}.{n}" in self.fault.get("open", ()) for b in mine for n in b["vcc"] + b["gnd"])

    def boots(self):
        """FPGA 能从 flash 里读出位流吗：两边都有电，复位松开了，四根线都通。"""
        return self.fed("U1") and self.fed("U2") and self.volt("U1.8") > 2.0 and self.talk(
            [("U1.15", "U2.6"), ("U1.16", "U2.1"), ("U1.14", "U2.5"), ("U2.2", "U1.17")])

    def seen(self):
        """电脑认得出 USB 桥吗：桥有电，没有被复位，12 MHz 晶体和 12 kΩ 参考电阻都好，D+、D− 一直通到插座。"""
        same = lambda a, b: self.at.get(a, a) == self.at.get(b, b)           # noqa: E731
        ref = self.fault.get("value", {}).get("R10", self.board.parts["R10"].size)
        ok = self.usb and self.fed("U4") and self.volt("U4.14") > 2.0 and "Y2" in self.parts and "R10" in self.parts and abs(ref / 12e3 - 1) < 0.05
        return ok and same("U4.2", "Y2.1") and same("U4.3", "Y2.3") and not same("U4.2", "U4.3") and self.at["U4.2"] != "GND" != self.at["U4.3"] \
            and same("U4.6", "R10.1") and same("R10.2", "J1.A1") and same("U4.8", "J1.A6") and same("U4.7", "J1.A7") \
            and not same("U4.7", "U4.8") and all(self.pad[n] == n for n in ("USB_DP", "USB_DM"))

    def flash_id(self):
        """电脑经过 USB 桥问 flash 是谁：桥拉低复位线，U9 接通，四根线通到 flash。"""
        lines = [("U4.16", "U2.6"), ("U4.17", "U2.5"), ("U4.21", "U2.1"), ("U2.2", "U4.18")]
        return self.seen() and self.fed("U2") and self.fed("U9") and self.talk(lines, {"U4.24": "down", "U4.18": ""})
