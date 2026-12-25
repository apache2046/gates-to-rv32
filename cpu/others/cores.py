"""有哪些处理器、每一颗怎么编译：别的脚本都从这里取。想再接一颗核，就在 CORES 里加一项，在 adapters/ 里写一个转接头。"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UP = ROOT / ".tools/cores"                       # tools/setup_cores.py 下载到这里
CPU = ROOT / "cpu"


def rel(base: str, names: str) -> list[Path]:
    return [UP / base / n for n in names.split()]


IBEX_PRIM = "vendor/lowrisc_ip/ip/prim/rtl"
COMMON = [CPU / "common" / f"{n}.sv" for n in ("alu_pkg", "rv_pkg", "alu", "regfile", "decoder", "lsu")]
SOURCES: dict[str, list[Path]] = {
    "picorv32": rel("picorv32", "picorv32.v"),
    "serv": rel("serv/rtl", "serv_aligner.v serv_alu.v serv_bufreg.v serv_bufreg2.v serv_compdec.v serv_csr.v serv_ctrl.v serv_debug.v "
                            "serv_decode.v serv_immdec.v serv_mem_if.v serv_rf_if.v serv_rf_ram.v serv_rf_ram_if.v serv_rf_top.v serv_state.v serv_top.v"),
    "hazard3": rel("hazard3/hdl", "hazard3_core.v hazard3_cpu_2port.v arith/hazard3_alu.v arith/hazard3_branchcmp.v arith/hazard3_mul_fast.v "
                                  "arith/hazard3_muldiv_seq.v arith/hazard3_onehot_encode.v arith/hazard3_onehot_priority.v "
                                  "arith/hazard3_onehot_priority_dynamic.v arith/hazard3_priority_encode.v arith/hazard3_shift_barrel.v "
                                  "hazard3_csr.v hazard3_decode.v hazard3_frontend.v hazard3_instr_decompress.v hazard3_irq_ctrl.v hazard3_pmp.v "
                                  "hazard3_power_ctrl.v hazard3_regfile_1w2r.v hazard3_triggers.v"),
    "ibex": rel("ibex", f"{IBEX_PRIM}/prim_ram_1p_pkg.sv {IBEX_PRIM}/prim_secded_pkg.sv rtl/ibex_pkg.sv rtl/ibex_alu.sv rtl/ibex_branch_predict.sv "
                        "rtl/ibex_compressed_decoder.sv rtl/ibex_controller.sv rtl/ibex_counter.sv rtl/ibex_cs_registers.sv rtl/ibex_csr.sv "
                        "rtl/ibex_decoder.sv rtl/ibex_ex_block.sv rtl/ibex_fetch_fifo.sv rtl/ibex_id_stage.sv rtl/ibex_if_stage.sv "
                        "rtl/ibex_load_store_unit.sv rtl/ibex_multdiv_fast.sv rtl/ibex_multdiv_slow.sv rtl/ibex_prefetch_buffer.sv rtl/ibex_pmp.sv "
                        "rtl/ibex_wb_stage.sv rtl/ibex_register_file_fpga.sv rtl/ibex_core.sv rtl/ibex_top.sv"),
    "vexriscv": rel("vexriscv/pythondata_cpu_vexriscv/verilog", "VexRiscv_Min.v"),
    "vexriscv_lite": rel("vexriscv/pythondata_cpu_vexriscv/verilog", "VexRiscv_Lite.v"),
    "femtorv32": rel("femtorv32", "femtorv32_quark.v"),
    "multi": COMMON[:3] + [CPU / "multi/regfile_1r.sv", *COMMON[4:], CPU / "multi/core_multi.sv"],
    "single": [*COMMON, CPU / "single/core_single.sv"],
    "pipe": [*COMMON, CPU / "pipe/core_pipe.sv"],
    "trap": [*COMMON, CPU / "trap/csr.sv", CPU / "trap/core_trap.sv"],
    "sys": [CPU / f"sys/rtl/{n}.sv" for n in ("sys_pkg", "ram", "rvc", "decode", "alu", "regfile", "muldiv", "bpred", "icache", "fetch", "wbuf",
                                              "dcache", "lsu", "csr", "debug", "custom_unit", "core_sys")],
}
# 综合时要改一个词。ibex_top.sv 里写着 logic unused_scramble_inputs = 一串信号：变量声明后面的等号只在仿真开头算一次，不是连线。
# Verilator 放过了它；slang 照标准办事，不肯把它变成电路。换成 wire，等号就是连线了。改的是 build/ 里的拷贝
SYNTH_PATCH = {"ibex": ("ibex_top.sv", "logic unused_scramble_inputs =", "wire unused_scramble_inputs =")}
INCLUDE = {"hazard3": [UP / "hazard3/hdl"]}
# Ibex 的头文件和几百个库模块放在同一个目录里。把整个目录交给 Verilator，它会顺着名字把用不到的库模块也找出来编译；
# 所以只把这几个头文件单独挑出来
HEADERS = {"ibex": rel("ibex", f"{IBEX_PRIM}/prim_assert.sv {IBEX_PRIM}/prim_assert_dummy_macros.svh {IBEX_PRIM}/prim_assert_sec_cm.svh "
                               f"{IBEX_PRIM}/prim_assert_standard_macros.svh {IBEX_PRIM}/prim_assert_yosys_macros.svh {IBEX_PRIM}/prim_flop_macros.sv "
                               "vendor/lowrisc_ip/dv/sv/dv_utils/dv_fcov_macros.svh rtl/ibex_pmp_reset_default.svh")}


@dataclass
class Core:
    zh: str                                      # 一句话说明
    src: str                                     # SOURCES 里的哪一项
    adapter: str                                 # adapters/ 里的哪个文件
    params: dict[str, int] = field(default_factory=dict) # 转接头的参数
    isa: str = "rv32i"
    defs: list[str] = field(default_factory=list)              # 两种编译都要的宏
    retire: list[str] = field(default_factory=list)            # 只在仿真时加的宏：打开它自己的退休口
    ideal: bool = False                          # 只能配理想存储器（--lat 0）
    late: bool = False                           # 写数据比地址晚一个周期
    fence_reads: bool = False                    # 执行 fence 时会在访存口上多读一次
    cached: bool = False                         # 带 D-cache：访存口上看不到每一条访存指令
    base: int = 0                                # RAM 从哪里开始
    one_port: bool = False                       # 只有一个存储器口（算面积时用哪一种空壳）
    known: dict[str, str] = field(default_factory=dict)        # 已经查明、不算接错了的不一致：测试名 → 原因
    slang: bool = False                          # 用 yosys 的 slang 前端读（自带的前端读不动）
    more: list[str] = field(default_factory=list)              # 转接头还要用到的别的文件

    @property
    def lat(self) -> int:
        return 0 if self.ideal else 1


PICO, HAZ, IBEX = dict(src="picorv32", adapter="picorv32", retire=["RISCV_FORMAL"], one_port=True,
                       known={"fence": "fence 的 rd 字段是保留的，规范要求忽略它；PicoRV32 照写不误"}), \
    dict(src="hazard3", adapter="hazard3", retire=["RISCV_FORMAL", "HAZARD3_RVFI_STANDALONE"], late=True), \
    dict(src="ibex", adapter="ibex", defs=["SYNTHESIS"], retire=["RVFI"], slang=True)
SERV = dict(src="serv", adapter="serv", retire=["RISCV_FORMAL"], fence_reads=True)
CORES: dict[str, Core] = {
    # ── 我们自己的 ──
    "single": Core("core_single：单周期", "single", "ours_ideal", defs=["CORE=core_single"], ideal=True),
    "multi": Core("core_multi：多周期", "multi", "ours_multi", one_port=True),
    "pipe": Core("core_pipe：五级流水", "pipe", "ours_ideal", defs=["CORE=core_pipe"], ideal=True),
    "trap": Core("core_trap：五级流水 + CSR 和 trap", "trap", "ours_ideal", defs=["CORE=core_trap"], ideal=True),
    "sys": Core("core_sys：关掉全部可选功能", "sys", "ours_sys"),
    "sys_c": Core("core_sys：两个 4 KiB 的 cache + 分支预测", "sys", "ours_sys", params=dict(BPRED=3, IC_BYTES=4096, DC_BYTES=4096, HIGH=1),
                  cached=True, base=0x80000000),
    # ── 别人的 ──
    "serv": Core("SERV，一位一位地算", params=dict(W=1), **SERV),
    "serv4": Core("SERV，每个周期 4 位（QERV）", params=dict(W=4), **SERV),
    "pico": Core("PicoRV32，默认配置", params={}, **PICO),
    "vex": Core("VexRiscv，LiteX 的 Min 配置", "vexriscv", "vexriscv"),
    "hazard3": Core("Hazard3，最小的配置", params={}, **HAZ),
    "ibex": Core("Ibex，small 配置去掉乘除法", params={}, **IBEX),
    # ── 同一颗核的别的接法和配置 ──
    "pico_slow": Core("PicoRV32，不用 look-ahead 接口", params=dict(LOOKAHEAD=0), **PICO),
    "pico_barrel": Core("PicoRV32，加桶形移位器", params=dict(BARREL_SHIFTER=1), **PICO),
    "pico_small": Core("PicoRV32，寄存器堆只有一个读口", params=dict(REGS_DUALPORT=0, TWO_STAGE_SHIFT=0, CATCH=0), **PICO),
    "serv_csr": Core("SERV，带 CSR 和 trap", params=dict(W=1, CSR=1), **SERV),
    "hazard3_fast": Core("Hazard3，打开换速度的选项", params=dict(FAST=1, BTB=1, TRAPS=1), known={"fence": "fence 的 rd 字段不是 0，它就报非法指令；规范要求忽略那个字段"}, **HAZ),
    "ibex_wb": Core("Ibex，三级流水 + 分支加法器", params=dict(BRANCH_ALU=1, WRITEBACK=1), **IBEX),
    "femto": Core("FemtoRV32-Quark（练习 adapter 的参考答案）", "femtorv32", "../sol/adapter", defs=["BENCH"], one_port=True,
                  known={"fence": "译码只看一位（instr[3]），把 fence 当成了 jal"}),
    # ── 带乘除法的 ──
    "pico_m": Core("PicoRV32，加乘除法", params=dict(MULDIV=1, BARREL_SHIFTER=1), isa="rv32im", **PICO),
    "hazard3_m": Core("Hazard3，加乘除法，打开换速度的选项", params=dict(MULDIV=1, FAST=1, BTB=1, TRAPS=1), isa="rv32im",
                      known={"fence": "fence 的 rd 字段不是 0，它就报非法指令；规范要求忽略那个字段"}, **HAZ),
    "ibex_m": Core("Ibex，maxperf 配置", params=dict(MULDIV=2, BRANCH_ALU=1, WRITEBACK=1), isa="rv32im", **IBEX),
    "sys_m": Core("core_sys：两个 cache + 分支预测 + 乘除法", "sys", "ours_sys", params=dict(M_EXT=1, FAST_MUL=1, BPRED=3, IC_BYTES=4096, DC_BYTES=4096, HIGH=1), isa="rv32im", cached=True, base=0x80000000),
}
