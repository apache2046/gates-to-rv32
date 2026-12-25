#!/usr/bin/env python3
"""测试台自己可不可信？把别人的核（和我们的转接头）各改坏一行，看抓不抓得住。

    python3 bugs.py            全部
    python3 bugs.py 名字…       只跑这几份
每一份都跑 41 个官方测试两遍：存储器 latency 1；存储器快慢随机、随机不肯收请求。
“应该抓不住”的也列在这里：没有看的东西，就检查不出来。改的都是 build/ 里的拷贝，下载的源文件不动。
"""
from __future__ import annotations

import sys

import flow

# 名字: (哪颗核, 改了什么, 补丁或宏, latency 1 抓得住吗, 随机快慢抓得住吗)
BUGS = {
    # PicoRV32 的作者自己在源代码里埋的五个，用宏打开：他们也要确认自己的验证环境抓得住
    "pico_001": ("pico", "写回时，寄存器号的最低位翻了", "PICORV32_TESTBUG_001", True, True),
    "pico_002": ("pico", "写回的数，最低位翻了", "PICORV32_TESTBUG_002", True, True),
    "pico_003": ("pico", "只是退休口报错了寄存器号", "PICORV32_TESTBUG_003", True, True),
    "pico_004": ("pico", "只是退休口报错了写回的数", "PICORV32_TESTBUG_004", True, True),
    "pico_005": ("pico", "只是退休口报错了下一条的 pc", "PICORV32_TESTBUG_005", False, False),
    # 下面是我们改的
    "serv_sltu": ("serv", "无符号比较也做了符号扩展", ("serv_alu.v", "wire rs1_sx  = i_rs1[B] & i_cmp_sig;", "wire rs1_sx  = i_rs1[B];"), True, True),
    "hazard3_fwd": ("hazard3", "forwarding 挑了更旧的那个值", ("hazard3_core.v", """			xm_rd_nxt == d_rs1_predecoded_nxt ? 3'b010 :
			mw_rd_nxt == d_rs1_predecoded_nxt ? 3'b001 : 3'b100;""", """			mw_rd_nxt == d_rs1_predecoded_nxt ? 3'b001 :
			xm_rd_nxt == d_rs1_predecoded_nxt ? 3'b010 : 3'b100;"""), True, True),
    "ibex_lb": ("ibex", "lb 从第 2 个字节取数时，符号位取错了", ("ibex_load_store_unit.sv", "rdata_b_ext = {{24{data_rdata_i[23]}}, data_rdata_i[23:16]};",
                                                "rdata_b_ext = {{24{data_rdata_i[31]}}, data_rdata_i[23:16]};"), True, True),
    # 我们自己的转接头：没有看 gnt。存储器随时肯收的时候，它一直是对的
    "gnt": ("pico", "转接头没有看 gnt", ("picorv32.sv", "else if (req && gnt) sent <= 1'b1;", "else if (req)        sent <= 1'b1;"), False, True),
}


def main() -> int:
    names = sys.argv[1:] or list(BUGS)
    bad = 0
    for name in names:
        core, what, how, fast, shaky = BUGS[name]
        patch, defs = (None, (how,)) if isinstance(how, str) else (how, ())
        sim = flow.build(core, patch=patch, defs=defs, tag=f"bug_{name}")
        got = [not flow.official_tests(core, sim, opts)[0] for opts in ([], ["--jitter", "1"])]
        ok = got == [fast, shaky]
        bad += not ok
        words = ["抓住了" if g else "没有抓住" for g in got]
        print(f"{'PASS' if ok else 'FAIL'}  {name:<12} latency 1：{words[0]}，随机快慢：{words[1]}    {what}" + ("" if ok else "（和预期不同）"), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
