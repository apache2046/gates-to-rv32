# 附录“自测题”里的手写代码题。目标的含义见 ../common.mk 开头，这个目录里只有练习：
#   make ex-sfifo           检查 ex/sfifo.sv；加 SOL=1 改为检查参考答案 sol/sfifo.sv
#   make ex-sfifo DUT=路径  检查另一份写法，例如 DUT=bugs/sfifo__short.sv
#   make bugs               bugs/ 里每一份写错的版本都要被对应的测试台抓住，并打印它说了什么
#   make lint-sol           参考答案的静态检查，还要三件工具都读得进去
#   make ram-styles         双口 RAM 的三种写法，综合出来各用几个触发器（三种都先过一遍测试台）
#   make check              以上全部
# 练习：s2p rst_sync clkgate sfifo arb clkdiv psync sdpram afifo
EX        = s2p rst_sync clkgate sfifo arb clkdiv psync sdpram afifo
OWN_CHECK = 1
include ../common.mk

# 异步 FIFO 用到现成的两级同步器；-DCDC_SIM 打开它里面的“采到新值还是旧值说不准”模型
DEPS_ex_afifo = cdc_sim.sv sync2.sv
FLAGS_afifo   = -DCDC_SIM

# 仿真过了，还要能变成电路：每道题最后都由 Yosys 综合一次。有几道题另外还看结构，judge.py 的参数写在这里
JUDGE_psync  = cdc psync
JUDGE_sdpram = ram sdpram 1 24
JUDGE_afifo  = cdc afifo --data mem sync2.sv

DUTFILE = $(or $(DUT),$(EXDIR)/$*.sv)
$(addprefix ex-,$(EX)): ex-%: | $(B)
	$(call iv,$(IVFLAGS) $(FLAGS_$*) -s tb_$* -o $(B)/ex_$*.vvp $(DEPS_ex_$*) $(DUTFILE) ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp $(PLUS))
	@$(PY) judge.py $(or $(JUDGE_$*),synth $*) $(DUTFILE)

# 写错的版本：文件名里 __ 前面是题目。每一份都要由测试台（或者结构检查）自己判错，不能是编译不过
BUGS = $(basename $(notdir $(wildcard bugs/*.sv)))
.PHONY: bugs lint-sol ram-styles check
bugs: | $(B)
	@for f in $(BUGS); do t=$${f%%__*}; \
	  $(MAKE) -s ex-$$t DUT=bugs/$$f.sv > $(B)/bug_$$f.log 2>&1; rc=$$?; \
	  if [ $$rc -eq 0 ] || ! grep -q "^FAIL" $(B)/bug_$$f.log; \
	  then cat $(B)/bug_$$f.log; echo "FAIL  没有抓住 bugs/$$f.sv"; exit 1; fi; \
	  echo "抓住 bugs/$$f.sv"; \
	  awk '/^PASS/ {d = ""} /^  [^ ]/ && d == "" {d = $$0} /^FAIL/ {if (d == "") {d = $$0; sub(/^FAIL/, "", d)}; print "    " d; exit}' $(B)/bug_$$f.log; done

lint-sol: | $(B)
	@for e in $(EX); do \
	  d=$$([ $$e = afifo ] && echo sync2.sv); \
	  $(VERILATOR) $(VLFLAGS) --top-module $$e $$d sol/$$e.sv || exit 1; \
	  $(YOSYS) -q -p "read_verilog -sv $$d sol/$$e.sv; synth -top $$e" || exit 1; \
	  echo "PASS  sol/$$e.sv：Verilator 没有警告，Yosys 能综合"; done

RAM_STYLES = sol/sdpram.sv alt/sdpram_short.sv alt/sdpram_guard.sv
ram-styles: | $(B)
	@for f in $(RAM_STYLES); do \
	  $(MAKE) -s ex-sdpram DUT=$$f > $(B)/style.log 2>&1; \
	  grep -q "^PASS  sdpram：" $(B)/style.log || { cat $(B)/style.log; echo "FAIL  $$f 没有通过测试台"; exit 1; }; done
	@$(PY) judge.py count sdpram $(RAM_STYLES)

check: $(B) lint-sol solutions bugs ram-styles
	@echo "CHECK PASS：interview"
