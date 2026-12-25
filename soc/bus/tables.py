#!/usr/bin/env python3
"""把同一个目标跑很多遍，汇成一张表。由 Makefile 调用：make matrix、make scan、make compare、make proofs。
加 --json 路径 时，同时把数字写进一个 JSON 文件（网页上的图就是用它画的）。"""
import json
import re
import subprocess
import sys

BUGS = [  # 文件名里的那一段、错在哪里
    ("lostb", "不看 bvalid，上一个 B 被盖掉"),
    ("together", "以为地址和数据总是一起到"),
    ("live", "rdata 没有寄存，跟着内部状态变"),
    ("waitb", "等到 bready 才肯举 bvalid"),
]


def make(*args):
    r = subprocess.run(["make", "-s", *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def pad(s, n):
    """按显示宽度补空格：一个汉字占两格"""
    return s + " " * (n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))


def sby(job, task):
    """返回（通过没有，第几步失败，哪条断言）"""
    rc, out = make(f"formal-{job}", f"T={task}")
    m = re.search(r"failed assertion \S*?\.?([A-Za-z_][\w]*) at .* step (\d+)", out)
    if rc and not m:
        sys.exit(f"{job} {task} 没有跑成：\n" + out[-1500:])
    return rc == 0, int(m[2]) if m else None, m[1] if m else None


def matrix():
    rows = []
    print(pad("取号机的版本", 32), pad("客气的主设备", 13), pad("随机停顿", 22), "形式验证")
    for tag, what in [(None, "正确的版本")] + BUGS:
        dut = [f"DUT=bugs/axil_ticket_{tag}.sv"] if tag else []
        polite, _ = make("sim-axil_ticket", "PLUS=+polite", *dut)
        rc, out = make("sim-axil_ticket", *dut)
        m = re.search(r"FAIL  axil_ticket：(\d+) ns", out)
        ok, step, rule = sby("axil_ticket", tag or "prove")
        rows.append(dict(tag=tag or "good", what=what, polite=polite == 0, ns=int(m[1]) if m else None, step=step, rule=rule))
        print(pad(what, 32), pad("没发现" if polite == 0 else "抓住了", 13),
              pad("没发现" if rc == 0 else f"第 {int(m[1]) // 10} 个周期抓住", 22), "证明完毕" if ok else f"第 {step} 步抓住（{rule}）")
    return rows


def cycles(maxb, out, lat):
    rc, text = make("sim-axi_reader", "PLUS=+bench", f"P=-Ptb_axi_reader.MAXB={maxb} -Ptb_axi_reader.OUT={out} -Ptb_axi_reader.LAT={lat}")
    m = re.search(r"cycles=(\d+)", text)
    if rc or not m:
        sys.exit(text[-1500:])
    return int(m[1])


def scan():
    lats, beats, outs = [5, 20, 60], [1, 2, 4, 8, 16, 32, 64, 128, 256], [1, 2, 3, 4, 5, 6, 8]
    data = dict(words=512, lats=lats, beats=beats, outs=outs, burst={}, outstanding={})
    print("读 512 个字用了多少个周期。一次只发一个 burst，改变 burst 的长度：")
    print(pad("第一拍等几个周期", 18), *(f"{b:>5}拍" for b in beats))
    for lat in lats:
        r = [cycles(b, 1, lat) for b in beats]
        data["burst"][lat] = r
        print(pad(f"LAT = {lat}", 18), *(f"{c:>7}" for c in r))
    print("\nburst 固定 16 拍，改变同时在路上的个数：")
    print(pad("第一拍等几个周期", 18), *(f"{o:>5}个" for o in outs))
    for lat in lats:
        r = [cycles(16, o, lat) for o in outs]
        data["outstanding"][lat] = r
        print(pad(f"LAT = {lat}", 18), *(f"{c:>7}" for c in r))
    return data


def cells(files, top, params=""):
    script = f"read_verilog -sv {files}; {'chparam ' + params + ' ' + top + ';' if params else ''} synth -top {top} -flatten; stat"
    r = subprocess.run(["yosys", "-p", script], capture_output=True, text=True)
    text = r.stdout[r.stdout.rfind("=== "):]                 # synth 自己也打印一次统计，只要最后那一份
    total = re.search(r"^\s+(\d+) cells$", text, re.M)
    if r.returncode or not total:
        sys.exit(r.stdout[-1500:] + r.stderr[-800:])
    ff = sum(int(n) for n, _ in re.findall(r"^\s+(\d+)\s+(\$_\w*DFF\w*)", text, re.M))
    return int(total[1]), ff


def compare():
    apb = re.search(r"不等待的取号机：一次传输 (\d+) 个周期", make("sim-apb_ticket")[1])[1]
    wb = make("sim-wb_ticket")[1]
    wb0, wb1 = (int(x) for x in re.findall(r"连取 4 张用了 (\d+) 个周期", wb))
    lite = make("sim-axil_ticket", "PLUS=+polite")[1]
    via = make("sim-axil_ticket", "PLUS=+polite", "DUT=axil_ticket_apb.sv axil_apb.sv apb_ticket.sv")[1]
    speed = [re.search(r"连着读 8 次用了 (\d+) 个周期，连着写 8 次用了 (\d+) 个周期", t) for t in (lite, via)]
    bridge = "axil_ticket_apb.sv axil_apb.sv apb_ticket.sv"
    rows = [("APB", cells("apb_ticket.sv", "apb_ticket"), f"{int(apb):.1f}"),
            ("Wishbone，组合给出 ack", cells("wb_ticket.sv", "wb_ticket"), f"{wb0 / 4:.1f}"),
            ("Wishbone，寄存过的 ack", cells("wb_ticket.sv", "wb_ticket", "-set REG_ACK 1"), f"{wb1 / 4:.1f}"),
            ("AXI4-Lite", cells("axil_ticket.sv", "axil_ticket"), f"{int(speed[0][1]) / 8:.1f}"),
            ("AXI4-Lite → 桥 → APB", cells(bridge, "axil_ticket"), f"{int(speed[1][1]) / 8:.1f}")]
    print(pad("取号机的插头", 26), pad("单元", 8), pad("其中触发器", 12), "连着读，平均每次几个周期")
    for name, (n, ff), c in rows:
        print(pad(name, 26), pad(str(n), 8), pad(str(ff), 12), c)
    return [dict(name=n, cells=c[0], ff=c[1], cycles=float(s)) for n, c, s in rows]


JOBS = {  # 任务：应当通过的、应当被抓住的
    "arb_rr": ("prove cover", "fixed forget"),
    "mbus_ram": ("prove prove3 cover", "rush strb"),
    "mbus_xbar": ("bmc prove cover", "nolock early"),
    "mbus_apb": ("bmc prove cover", "skip"),
    "axil_ticket": ("bmc prove cover bridge", "lostb together live waitb"),
}


def proofs():
    bad = 0
    for job, (good, wrong) in JOBS.items():
        for task in good.split() + wrong.split():
            ok, step, rule = sby(job, task)
            want = task in good.split()
            bad += ok != want
            print(pad(f"{job} {task}", 24), "通过" if ok else f"第 {step} 步违反 {rule}", "" if ok == want else "   ← 和预期不一样")
    print("PASS  全部形式验证任务都和预期一致" if not bad else f"FAIL  {bad} 个任务和预期不一样")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    result = {"matrix": matrix, "scan": scan, "compare": compare, "proofs": proofs}[sys.argv[1]]()
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False)
