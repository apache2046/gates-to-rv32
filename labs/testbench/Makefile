# 自检、随机与覆盖率。目标的含义见 ../common.mk 开头，这一章特有的有：
#   make directed                         12 个固定步骤（深度 4）
#   make random PLUS="+mix +seed=7"       随机激励 + 参考模型 + scoreboard（深度 16），旋钮见 tb_random.sv 开头
#   make vdirected | vrandom              同样的测试台，换成 Verilator
#   make cov-directed | cov-random        用 Verilator 统计代码覆盖率，标注过的源文件在 build/annot_*/
#   make holes-directed | holes-random    没有完全覆盖的那几行
#   make twin                             参考模型和设计犯同一个错会怎样
#   make urand                            两个仿真器的 $urandom 不一样
#   make shrink DUT=… DEPTH=4             把一次失败缩短到不能再短
#   make regress DUT=… N=40               换 40 个种子并行跑，失败的归档
#   make converge                         功能覆盖随周期数怎样增长
#   make walk                             算一算：固定的旋钮平均多久才能把队列写满
#   make mutate                           把 fifo.sv 自动改坏一百多次，给几种测试打分；make alive-mix 看谁漏了哪些
#   make mcy PLUS=+mix                    同样的事交给现成的工具 MCY：在网表上改 40 处
#   make methods                          四个错误版本，几种办法各查一遍，排成表
#   make echo                             串口回显：接收器、FIFO、发送器接成的小系统；lint-echo、fmax-echo 照旧
#                                         TB=… 换一份测试台；INNER=… 换掉系统里面的那个 FIFO
# 除了 urand，都可以加 DUT=bugs/fifo_lap.sv 换一份被测电路。
EX        = updown skidtb cover mutscore
OWN_CHECK = 1
include ../common.mk

# 接收器和发送器就用前面两章的那两份，一个字不改
UART      = ../fsmd/uart_rx.sv ../fsm/uart_tx.sv
DEPS_echo = $(UART) $(if $(INNER),$(INNER),fifo.sv)

FIFO = $(if $(DUT),$(DUT),fifo.sv)

.PHONY: directed random twin vdirected vrandom urand shrink regress converge mutate methods walk mcy echo

directed random twin: | $(B)
	$(IVERILOG) $(IVFLAGS) $(if $(DEPTH),-Ptb_$@.DEPTH=$(DEPTH) ,)-s tb_$@ -o $(B)/$@.vvp $(FIFO) $(if $(filter twin,$@),,fifo_cov.sv) tb_$@.sv
	$(VVP) -n $(B)/$@.vvp $(PLUS)

vrandom vdirected: v%: | $(B)
	$(VERILATOR) --binary --timing -Wno-fatal -Wno-lint --top-module tb_$* -Mdir $(B)/v_$* -o sim $(FIFO) fifo_cov.sv tb_$*.sv > $(B)/v_$*.log 2>&1 || (cat $(B)/v_$*.log; false)
	$(B)/v_$*/sim +verilator+quiet $(PLUS)

# Verilator 在每一行、每个分支、每一位上埋计数器，仿真结束时写出 .dat，verilator_coverage 再把它标到源文件上
cov-%: | $(B)
	@$(VERILATOR) --binary --timing --coverage -Wno-fatal -Wno-lint --top-module tb_$* -Mdir $(B)/c_$* -o sim cov.vlt $(FIFO) fifo_cov.sv tb_$*.sv > $(B)/c_$*.log 2>&1 || (cat $(B)/c_$*.log; false)
	$(B)/c_$*/sim +verilator+quiet +verilator+coverage+file+$(B)/$*.dat $(PLUS)
	verilator_coverage --annotate $(B)/annot_$* --annotate-min 1 $(B)/$*.dat

holes-%:
	@$(MAKE) -s cov-$* > $(B)/holes_$*.log || (cat $(B)/holes_$*.log; false)
	@grep "^ *[~%]" $(B)/annot_$*/$(notdir $(FIFO))

urand: | $(B)
	@$(IVERILOG) -g2012 -s tb_urand -o $(B)/urand.vvp urand.sv
	@$(VERILATOR) --binary -Wno-fatal -Wno-lint --top-module tb_urand -Mdir $(B)/v_urand -o sim urand.sv > $(B)/v_urand.log 2>&1 || (cat $(B)/v_urand.log; false)
	@echo "Icarus"; $(VVP) -n $(B)/urand.vvp
	@echo "Verilator"; $(B)/v_urand/sim +verilator+quiet

shrink regress converge mutate: PLUS ?= +mix
shrink: | $(B)
	@$(PY) shrink.py $(FIFO) $(or $(DEPTH),16) $(PLUS)
regress: | $(B)
	@$(PY) regress.py $(FIFO) $(or $(N),40) $(PLUS)
converge mutate methods walk: | $(B)
	@$(PY) $@.py

# 哪一种测试放过了哪些变异体
$(B)/mut/alive.txt: fifo.sv same.sv mutlib.py mutate.py fifo_cov.sv tb_directed.sv tb_random.sv
	@$(PY) mutate.py > /dev/null
alive-%: $(B)/mut/alive.txt
	@grep "^$*：" $<

# MCY 要一个自己的目录，数据库和每个变异体的结果都放在里面
mcy: | $(B)
	@rm -rf $(B)/mcy && mkdir -p $(B)/mcy && cp mcy/* fifo.sv fifo_cov.sv tb_random.sv $(B)/mcy/
	@echo "$(PLUS)" > $(B)/mcy/plus.txt
	@cd $(B)/mcy && mcy init > init.log 2>&1 && mcy run -j4 > run.log 2>&1 && mcy status || (tail -20 run.log; false)

echo: | $(B)
	$(IVERILOG) $(IVFLAGS) -s tb_echo -o $(B)/echo.vvp $(DEPS_echo) $(if $(DUT),$(DUT),echo.sv) fifo_cov.sv $(if $(TB),$(TB),tb_echo.sv)
	$(VVP) -n $(B)/echo.vvp $(PLUS)

# 练习的裁判：前两个检查你写的测试台，cover 检查你定的计划，mutscore 给测试台打分
ex-updown ex-skidtb: ex-%: | $(B)
	@$(PY) judge_tb.py $* $(EXDIR)/$*.sv
ex-cover: | $(B)
	@$(PY) judge_cover.py $(EXDIR)/cover.txt
ex-mutscore: | $(B)
	@$(PY) judge_mutscore.py $(EXDIR)/mutscore.sv

# 该通过的要通过，该抓住的要抓住
check: | $(B)
	@$(MAKE) -s directed PLUS=+cov > $(B)/check.log && $(MAKE) -s random PLUS="+mix +flags +reset" >> $(B)/check.log && echo "PASS  directed、random" || (cat $(B)/check.log; false)
	@for b in lap full32 push elseif deaf; do \
	  if $(MAKE) -s random DUT=bugs/fifo_$$b.sv PLUS="+mix +flags" > $(B)/check.log 2>&1; then echo "FAIL  random 没有抓住 bugs/fifo_$$b.sv"; exit 1; fi; done; echo "PASS  random 抓住了 5 份写错的 FIFO"
	@$(MAKE) -s random DEPTH=4 PLUS="+replay=cases/lap.txt +flags" > $(B)/check.log && ! $(MAKE) -s random DEPTH=4 DUT=bugs/fifo_lap.sv PLUS=+replay=cases/lap.txt >> $(B)/check.log 2>&1 \
	  && echo "PASS  cases/lap.txt：正确的通过，错误 A 报错" || (cat $(B)/check.log; false)
	@$(MAKE) -s twin DUT=bugs/fifo_lap.sv > $(B)/check.log && ! $(MAKE) -s twin >> $(B)/check.log 2>&1 && echo "PASS  twin：错的放行，对的报错" || (cat $(B)/check.log; false)
	@$(MAKE) -s echo > $(B)/check.log && echo "PASS  echo" || (cat $(B)/check.log; false)
	@for b in nowait silent baud; do \
	  if $(MAKE) -s echo DUT=bugs/echo_$$b.sv > $(B)/check.log 2>&1; then echo "FAIL  echo 没有抓住 bugs/echo_$$b.sv"; exit 1; fi; done; echo "PASS  echo 抓住了 3 种接错的线"
	@$(MAKE) -s lint-echo lint-updown lint-skid lint-bucket && echo "PASS  静态检查"
	@$(MAKE) -s solutions
	@echo "CHECK PASS：testbench"
