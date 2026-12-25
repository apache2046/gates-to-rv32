# 锁存器与触发器。目标的含义见 ../common.mk 开头，这一章用到的有：
#   make sim-sr_latch       门级的 SR 锁存器
#   make sim-loopback       把输出取反接回输入：锁存器和触发器各翻几次
#   make sim-latch_vs_ff    同一个 d、同一个 clk，锁存器和触发器各看到什么；FF=bugs/dff_ms_noinv.sv 换一只做错的触发器
#   make sim-dff_ms         量建立时间、保持时间；GD=2 把每个门的延迟改成 2 ns；PLUS=+one 只做一次试验并记下波形
#   make sim-spot           d 变了四次，找出哪一次离时钟沿太近
#   make sim-path           把时钟周期调短，看什么时候开始采错
#   make sim-hold           两只触发器直接相连，时钟晚到一点；把周期放长 100 倍也救不了
#   make sim-ffzoo          触发器一家放进同一张波形
#   make cells              Yosys 把它们各认成什么元件，放进 iCE40 FPGA 又用了什么
#   make pins               初值、复位和使能的先后：哪些正好有现成的元件
#   make ex-sr_nand         检查练习 ex/sr_nand.sv（练习的名字在下面的 EX 里）
# 门级的几个电路带着延迟和绕回来的线，是给仿真看的，不拿去综合，所以放在 DEMOS 里
GD      ?= 1
IVFLAGS  = -g2012 -Wall -Wno-timescale $(if $(filter-out 1,$(GD)),-Ptb_dff_ms.D=$(GD))
FF      ?= dff_ms.sv

DESIGNS = ffzoo
DEMOS   = sr_latch loopback latch_vs_ff dff_ms spot path hold
EX      = sr_nand t_from_d ff_rst_en count3 dffn_clr
DEPS_loopback    = d_latch.sv $(FF)
DEPS_latch_vs_ff = d_latch.sv $(FF)
DEPS_dff_ms      = d_latch.sv
DEPS_path        = d_latch.sv $(FF)
DEPS_hold        = d_latch.sv $(FF)
DEPS_ex_t_from_d  = ffzoo.sv
DEPS_ex_ff_rst_en = ffzoo.sv
DEPS_ex_count3    = ffzoo.sv
include ../common.mk

# 这个测试台没有自己的设计，被测的就是 dff_ms
sim-spot: | $(B)
	$(call iv,$(IVFLAGS) -s tb_spot -o $(B)/tb_spot.vvp d_latch.sv $(FF) tb_spot.sv)
	$(VVP) -n $(B)/tb_spot.vvp

.PHONY: cells pins
cells:
	@$(PY) cells.py
pins:
	@$(PY) cells.py --file=ffpins.sv --ice
