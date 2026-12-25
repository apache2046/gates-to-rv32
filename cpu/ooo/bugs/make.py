#!/usr/bin/env python3
"""从正确的源文件做出 bugs/ 里每一份改坏的处理器。改了 rat.sv、rs.sv、lsq.sv、core_ooo.sv 之后要重新运行一次：
python3 -B bugs/make.py      要改的那段文字找不到就报错，不会悄悄做出一份没有改坏的。"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUGS = {
    # 名字: [(原来的, 改坏的), …]
    "rat__clear": [("if (clr[k] && map[clr_rd[k]] == clr_id[k]) waiting", "if (clr[k]) waiting")],
    "core_ooo__nobypass": [("if (cdb_v[b] && cdb_id[b] == who[k]) begin", "if (1'b0 && cdb_v[b] && cdb_id[b] == who[k]) begin")],
    "core_ooo__intra": [("if (k >= 2 && p0.we && p0.rd == id_rs[k]) begin", "if (k == 2 && p0.we && p0.rd == id_rs[k]) begin")],
    "lsq__unknown": [("if (m < n && we[s] && !ak[s]) stop = 1'b1;", "if (m < n && we[s] && !ak[s] && !ra[s]) stop = 1'b1;")],
    "lsq__partial": [("full = rb[s] && (mask[s] & mask[q]) == mask[q];", "full = rb[s];")],
    "lsq__oldest": [("if (m < n && we[s] && ak[s] && !flt[s] && addr[s][31:2]", "if (m < n && !hit && we[s] && ak[s] && !flt[s] && addr[s][31:2]")],
    "lsq__late": [("if (int'(cnt) < N && !infl[tail]) ", "if (int'(cnt) < N) "), ("if (int'(cnt) < N - 1 && !infl[tail] && !infl[tail1])", "if (int'(cnt) < N - 1)"),
                  ("assign live   = dresp_valid && (sent[r] || (ld_fire && r == li)) && !flush;", "assign live   = dresp_valid && int'(IW'(r - head)) < int'(cnt) && !we[r] && ak[r] && !fin[r] && !flush;")],
    "core_ooo__flushrat": [("        .clk, .rst (rst || flush),\n        .set ({disp1 && p1.we", "        .clk, .rst,\n        .set ({disp1 && p1.we")],
    "core_ooo__exc1": [("rob_done[h1] && !s1.exc && !rob_wrong[h1]", "rob_done[h1] && !rob_wrong[h1]")],
    "core_ooo__irqany": [("irq_pending && (used == 7'd0 || fresh) && !stopped", "irq_pending && !stopped")],
    "core_ooo__irqlate": [("irq_pending && (used == 7'd0 || fresh) && !stopped", "irq_pending && fresh && !stopped"), ("            fresh <= go0;\n", "            fresh <= go0 && !s0.mret;\n")],
    "rs__mdorder": [("(!go[p] || age < best)", "(!go[p] || (INORDER ? age > best : age < best))")],
    "rs__youngest": [("(!go[p] || age < best)", "(!go[p] || (INORDER ? age < best : age > best))")],
    "lsq__nofwd": [("&& !stop && (!hit || full)", "&& !stop && !hit")],
    # 正文演示用的，不在表里：取数从来不等
    "lsq__bold": [("if (m < n && we[s] && !ak[s]) stop = 1'b1;", "if (m < n && we[s] && !ak[s]) stop = 1'b0;")],
    # 留给练习的，正文不提
    "core_ooo__hunt": [("                for (int b = 0; b < BUSES; b++)                     // 正好这个周期算完", "                for (int b = 0; b < BUSES - 1; b++)                 // 正好这个周期算完")],
}


def main() -> int:
    for name, pairs in BUGS.items():
        src = HERE.parent / f"{name.split('__')[0]}.sv"
        t = src.read_text(encoding="utf-8")
        for a, b in pairs:
            if t.count(a) != 1:
                sys.exit(f"{name}：在 {src.name} 里找到 {t.count(a)} 处要改的文字，应当正好 1 处：\n{a}")
            t = t.replace(a, b)
        (HERE / f"{name}.sv").write_text(t, encoding="utf-8")
    known = {f"{n}.sv" for n in BUGS}
    extra = [p.name for p in HERE.glob("*.sv") if p.name not in known]
    print(f"做好了 {len(BUGS)} 份" + (f"；不认识的文件：{extra}" if extra else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
