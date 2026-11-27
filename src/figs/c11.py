"""第 11 章的手绘图：退休口、逐条对拍、形式验证的搭法。"""
from figlib import Fig
from reg import fig


@fig("c11_retire")
def retire():
    f = Fig(800, 300)
    cpu = f.box(40, 70, 150, 110, "处理器", "不管里面是什么结构", role="seq", size=15)
    f.text(115, 46, "程序在里面运行", 11.5, "f-ink2")
    f.wire(cpu.r, "h", 250, role="hot", width=2.4)
    f.text(220, 112, "ret", 12.5, "t-hot", mono=True, weight=700)
    # 一条退休记录
    fields = [("pc", "0000001c", "comb"), ("insn", "00b52023", "comb"), ("rs1 / rs2", "a0 / a1", "data"), ("rd", "—", "seq"),
              ("mem_addr", "00000100", "mem"), ("mem_wdata", "00000037", "mem"), ("next_pc", "00000020", "comb")]
    x = 250
    for name, val, role in fields:
        w = 76 if name != "rs1 / rs2" else 80
        f.rect(x, 96, w, 58, f"f-{role}", 5, 'stroke-width="1.3"')
        f.text(x + w / 2, 112, name, 10.5, f"t-{role}", mono=True, weight=700)
        f.text(x + w / 2, 136, val, 11, "f-ink", mono=True, weight=600)
        x += w + 2
    f.text(520, 78, "每执行完一条指令，交出一条记录：读了什么、写了什么、接下来去哪", 12, "f-ink", weight=650)
    f.text(508, 172, "sw a1, 0(a0)", 11.5, "f-ink2", mono=True, anchor="end")
    users = [("逐条对拍", "和模拟器的记录一行行比", 310), ("功能覆盖", "数一数哪些情形出现过", 510), ("形式验证", "和规范比，对所有指令", 700)]
    for name, sub, cx in users:
        f.box(cx - 92, 222, 184, 56, name, sub, role="ctl", size=13.5)
        f.wire((cx, 190), "v", 222, role="ink")
    f.line(310, 190, 700, 190, role="ink", width=1.6)
    f.wire((520, 154), "v", 190, role="ink", arrow=False)
    return f


@fig("c11_cosim")
def cosim():
    f = Fig(800, 300)
    hexf = f.box(24, 122, 96, 50, "prog.hex", role="mem", size=13, mono=True)
    iss = f.box(170, 50, 150, 54, "rvsim", "指令集模拟器", role="comb", size=14, mono=True)
    rtl = f.box(170, 190, 150, 54, "RTL 仿真", "你的处理器", role="seq", size=14)
    f.dot(144, 147, "ink")
    f.wire(hexf.r, "h", 144, "v", iss.cy, "h", iss.x, role="ink")
    f.wire((144, 147), "v", rtl.cy, "h", rtl.x, role="ink")
    rows_a = ["00000020 00028767 x14 00000024", "00000028 04d00793 x15 0000004d", "0000002c 0100006f x00 00000000"]
    rows_b = ["00000020 00028767 x14 00000024", "00000029 04d00793 x15 0000004d", "0000002d 0100006f x00 00000000"]
    for (rows, y0, src) in ((rows_a, 44, iss), (rows_b, 184, rtl)):
        f.wire(src.r, "h", 362, role="ink")
        for i, t in enumerate(rows):
            bad = i >= 1
            f.rect(362, y0 + i * 22, 250, 20, "f-hot" if (bad and i == 1) else "f-paper", 3, 'stroke-width="1"')
            f.text(370, y0 + i * 22 + 10, t, 10.5, "f-ink", anchor="start", mono=True, weight=700 if (bad and i == 1) else 400)
    f.text(487, 30, "模拟器的记录", 11, "t-comb", weight=650)
    f.text(487, 264, "处理器的记录", 11, "t-seq", weight=650)
    cmpb = f.box(660, 116, 116, 62, "逐行比较", "rvcheck", role="ctl", size=13.5)
    f.wire((612, 76), "h", 718, "v", cmpb.y, role="ink")
    f.wire((612, 216), "h", 718, "v", cmpb.y2, role="ink")
    f.text(487, 147, "第 1 行相同，第 2 行的 pc 不同：就停在这里报告", 11.5, "t-hot", weight=650)
    f.text(400, 290, "不必等程序跑完，也不必猜错误会不会传到最后：第一条出错的指令当场现形。", 11.5, "f-ink2")
    return f


@fig("c11_formal")
def formal():
    f = Fig(800, 286)
    f.text(120, 22, "求解器任意选取", 12.5, "f-ink", weight=700)
    ins = [("任意一条指令", 56), ("任意的寄存器内容", 106), ("任意的存储器数据", 156)]
    for name, y in ins:
        f.box(30, y, 180, 36, name, role="gold", size=12.5)
    cpu = f.box(290, 60, 150, 100, "处理器", "被检查的设计", role="seq", size=14.5)
    for _, y in ins:
        f.wire((210, y + 18), "h", 250, "v", 110, "h", 290, role="ink", arrow=(y == 106))
    f.wire(cpu.r, "h", 500, role="hot", width=2.2)
    f.text(470, 98, "ret", 12, "t-hot", mono=True, weight=700)
    spec = f.box(500, 176, 170, 74, "规范 rv_spec", "照手册另写一遍", role="comb", size=14)
    f.dot(500, 110, "hot")
    f.wire((500, 110), "v", 150, "h", 540, "v", 176, role="hot", width=1.6)
    f.text(550, 164, "它读到的：pc、指令、rs1、rs2", 10.5, "f-ink2", anchor="start")
    cmpb = f.box(690, 82, 86, 56, "= ?", "assert", role="ctl", size=18)
    f.wire((500, 110), "h", 690, role="hot", width=1.6)
    f.text(596, 100, "它写出的", 10.5, "f-ink2")
    f.wire(spec.r, "h", 733, "v", 138, role="comb")
    f.text(741, 178, "应该写出的", 10.5, "t-comb", weight=650, anchor="start")
    f.text(400, 274, "只要存在任何一条指令、任何一组数值让两边不相等，求解器就会把它找出来。", 11.5, "f-ink2")
    return f
