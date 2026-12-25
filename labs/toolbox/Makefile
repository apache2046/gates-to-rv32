# 第一个电路：二选一。目标的含义见 ../common.mk 开头，常用的有：
#   make sim-mux2      仿真                 make sim-mux2 DUT=bugs/mux2_swapped.sv   换一份写错的设计
#   make lint-mux2     静态检查             make synth-mux2   综合     make sch-mux2   画原理图
#   make err-semicolon 看看各种常见的编译错误长什么样（semicolon、name、port 三种）
#   make ex-maj3       检查练习 ex/maj3.sv
DESIGNS = mux2
EX      = maj3 mux2_gates swap2 findbug mystery
DEPS_ex_swap2 = mux2.sv
include ../common.mk

err-%: | $(B)
	$(IVERILOG) $(IVFLAGS) -s tb_mux2 -o $(B)/err.vvp bugs/err_$*.sv tb_mux2.sv

# 练习 mux2_gates：不许出现 ?: 和 if，所以先看一眼源码
ex-mux2_gates: | $(B)
	@if sed 's,//.*,,' $(EXDIR)/mux2_gates.sv | grep -nE '\?|\bif\b|\bcase\b'; then echo "FAIL  这道题不许用 ?: 、if 和 case"; exit 1; fi
	$(IVERILOG) $(IVFLAGS) -s tb_mux2_gates -o $(B)/ex_mux2_gates.vvp $(EXDIR)/mux2_gates.sv ex/tb_mux2_gates.sv
	$(VVP) -n $(B)/ex_mux2_gates.vvp

# 练习 findbug：要改的是测试台。正确的设计必须放行，两份写错的必须抓住
ex-findbug: | $(B)
	@$(PY) judge_findbug.py $(EXDIR)/findbug.sv $(B)
