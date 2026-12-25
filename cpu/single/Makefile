# cpu/single：单周期处理器。每条命令是什么意思，见 ../cpu.mk 开头。这一章常用的有：
#   make step1 … step5    五个逐步长大的小处理器，各跑一个只用到已点亮指令的小测试（steps/）
#   make steps            第 N 步的处理器把前 N 个小测试全部跑一遍
#   make run-sum          在完整的处理器上跑 sum.s，停机时的寄存器和模拟器核对
#   make cosim-sum        逐条指令核对
#   make wave-sum         写出波形 build/sum.vcd
#   make decode-kinds     只看译码器给出的控制信号（decode-all37 是全部 37 条）
#   make path             试出每一类指令用到了数据通路上的哪些线（path/）
#   make eq-decoder       证明另一种写法的译码器和原来的等价（DEC= 换一份来比）
#   make size-decoder     译码器单独有多少个单元（DEC= 换一份来量）
#   make synth | depth    整个处理器用了多少单元 / 最长的路径有几级门
#   make area             面积花在哪些模块上
#   make fpga-ecp5        连同 64 个字的存储器放进一块 FPGA，最高能跑多快
#   make critpath         最慢的那条路，时间花在哪几段（源文件变了会先重新布局布线）
#   make ex-名字          检查练习：gcd decoder lsu fixdec twonew shorter
#   make check            全部检查
# “把处理器测到放心”一章也用这个目录，它的命令写在 verif/verif.mk 里
CORE  = core_single
RTL   = $(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv $(COMMON)/alu.sv $(COMMON)/regfile.sv \
        $(COMMON)/decoder.sv $(COMMON)/lsu.sv core_single.sv
PROGS = sum fib li bytes call hello arith mem branch jump
# 只查有限几个周期的时候，abc bmc3 比默认的 smtbmc yices 快好几倍；cover 和归纳它不会做，仍用默认的
FVFLAGS = $(if $(filter bmc,$(MODE)),--engine "abc bmc3")
EX    = gcd decoder lsu fixdec twonew shorter mystery hole assume trio
MAXGAP = 0
CHECKS = parts lint steps eq-decoder path cosim-all rvtests random vsim-rvtests vsim-random dpi fv fv-alive matrix solutions
include ../cpu.mk
include verif/verif.mk

# ── 逐步点亮 ──  STEP= 换一份写错的，例如 make step2 STEP=steps/bugs/step2__zeroext.sv
STEP_LIB = $(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv $(COMMON)/alu.sv $(COMMON)/regfile.sv $(COMMON)/lsu.sv
$(B)/step%.vvp: FORCE | $(B)
	$(call iv,$(IVFLAGS) -s tb_step -o $@ $(STEP_LIB) $(or $(STEP),steps/step$*.sv) steps/tb_step.sv)
step%: $(B)/step%.vvp
	@$(PY) steps/run.py --vvp $< steps/$@.s
steps: $(foreach n,1 2 3 4 5,$(B)/step$(n).vvp)
	@for n in 1 2 3 4 5; do for k in $$(seq 1 $$n); do $(PY) steps/run.py --quiet --vvp $(B)/step$$n.vvp steps/step$$k.s > $(B)/steps.log || { echo "第 $$n 步的处理器："; cat $(B)/steps.log; exit 1; }; done; done
	@echo "PASS  五个处理器，每个都通过了自己和前面各步的小测试"

# ── 译码器单独拿出来看 ──
eq-decoder: | $(B)
	@$(PY) alt/eq.py $(COMMON)/decoder.sv $(or $(DEC),alt/decoder_eq.sv)
size-decoder: | $(B)
	@$(YOSYS) -q -p "read_verilog -sv $(COMMON)/alu_pkg.sv $(COMMON)/rv_pkg.sv $(or $(DEC),$(COMMON)/decoder.sv); synth -top decoder -flatten; tee -q -o $(B)/size_decoder.stat stat"
	@grep " cells$$" $(B)/size_decoder.stat

# ── 每条指令用到哪些线 ──
$(B)/tb_path.vvp: FORCE | $(B)
	$(call iv,$(IVFLAGS) $(DEFS) -s tb_path -o $@ $(SOURCES) $(TB)/machine.sv path/tb_path.sv)
path: $(B)/tb_path.vvp
	@$(PY) $(T)/rvasm.py path/path.s -o $(B)/path.hex
	@$(VVP) -n $< +hex=$(B)/path.hex > $(B)/path.out || { cat $(B)/path.out; exit 1; }
	@$(PY) path/path.py $(B)/path.out $(if $(JSON),--json)

$(B)/ecp5_$(TAG)_s1.log: $(SOURCES) $(TB)/depth_top.sv | $(B)
	@$(MAKE) -s fpga-ecp5 > /dev/null
critpath: $(B)/ecp5_$(TAG)_s1.log
	@$(PY) path/critpath.py $(B)/ecp5_$(TAG)_s1.log $(B)/ecp5_$(TAG)_s2.log $(B)/ecp5_$(TAG)_s3.log $(if $(JSON),--json)

# alu.sv、regfile.sv 必须和前面两章里的是同一份，代码一个字都不差（alu_pkg.sv 开头的说明可以不同）
parts:
	@cmp $(COMMON)/alu.sv $(ROOT)/labs/alu/alu.sv && diff -I '^//' $(COMMON)/alu_pkg.sv $(ROOT)/labs/alu/alu_pkg.sv && cmp $(COMMON)/regfile.sv $(ROOT)/labs/mem/regfile.sv
	@echo "PASS  alu.sv、alu_pkg.sv、regfile.sv 和前面章节里的完全相同"

# ── 练习 ──
ex-gcd: $(VVP_TB)
	@$(PY) ex/judge_gcd.py $(EXDIR)/gcd.s $(VVP_TB)
ex-decoder: | $(B)
	@$(PY) alt/eq.py $(COMMON)/decoder.sv $(EXDIR)/decoder.sv
$(B)/ex_lsu.vvp: FORCE | $(B)
	$(call iv,$(IVFLAGS) -s tb_lsu -o $@ $(EXDIR)/lsu.sv ex/tb_lsu.sv)
ex-lsu: $(B)/ex_lsu.vvp
	@$(VVP) -n $<
# 三处错误各由一个示例程序抓到；都改好以后，再证明它和正确的译码器等价
ex-fixdec: | $(B)
	@$(MAKE) -s cosim-arith cosim-mem cosim-jump DUT=$(EXDIR)/fixdec/decoder.sv PLUS=+max=2000
	@$(PY) alt/eq.py $(COMMON)/decoder.sv $(EXDIR)/fixdec/decoder.sv
ex-twonew: | $(B)
	@$(PY) ex/judge_twonew.py $(EXDIR)/twonew/decoder.sv
ex-shorter: | $(B)
	@$(PY) ex/judge_shorter.py $(EXDIR)/shorter/core_single.sv
.PHONY: steps eq-decoder size-decoder path critpath parts ex-gcd ex-decoder ex-lsu ex-fixdec ex-twonew ex-shorter
