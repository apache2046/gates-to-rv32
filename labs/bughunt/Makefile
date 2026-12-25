# 项目 3：抓虫大赛。你写测试台，裁判拿它去测 14 个版本的 ptimer（2 份正确的，12 份各藏了一个错误）。
#
#   make try V=07         拿你的测试台测 07 号，看它说了什么；波形在 build/try.vcd。V=00 是正确的设计
#   make wave             打开刚才那次的波形
#   make cov              代码覆盖率：你的测试台把正确的设计走遍了没有
#   make ex-bughunt       交卷：评 ex/bughunt/ 里的全部测试台，抓住 10 个算过关（加 SOL=1 改评参考答案）
#   make grade-bughunt    同一件事，再把结果记到网页上
#   make reset-bughunt    把 ex/bughunt/ 恢复成最初的骨架，你写的另存为 .mine
#   make judge TB=文件     只评一份测试台。PLUS="+seed=2" 传运行参数；MINE=my.sv 再加一个你自己写的错误版本
#                         try 和 cov 也认 TB=，默认是 ex/bughunt/tb_hunt.sv
#   make lint-all         14 个版本都过一遍静态检查
#   make spec-pwm         规格书里的波形（pwm once buffer capture 四张），写到 build/spec_pwm.vcd
#   make trace-07         07 号错误的最短激励。这是谜底，先别跑
#   make depth            形式验证：每个错误离复位最少几个时钟沿。同样是谜底
#   make engines          同一个问题换三个求解引擎，各要多久
#   make same             形式验证：两份正确的设计和参考模型永远一样
#   make check            作者用：全套自检
#
# golden/ 里是正确的设计和谜底，sol/ 里是参考答案，bugs/ 里是错误版本：都先别打开。
OWN_CHECK = 1
EX = bughunt
include ../common.mk

TB   ?= ex/bughunt/tb_hunt.sv
V    ?= 00
NOS  := 01 02 03 04 05 06 07 08 09 10 11 12
FIGS := pwm once buffer capture

.PHONY: try wave cov judge lint-all depth engines traces specs same
try: | $(B)
	@$(PY) judge.py --try $(V) $(TB)

wave:
	@w=$$(ls $(B)/try.* 2> /dev/null | head -1); test -n "$$w" || { echo "还没有波形，先运行 make try V=07"; exit 1; }; \
	if command -v surfer > /dev/null; then surfer $$w; else gtkwave $$w; fi

cov: | $(B)
	@$(PY) cov.py $(TB) $(PLUS)

judge: | $(B)
	@$(PY) judge.py $(if $(PLUS),--plus "$(PLUS)") $(foreach m,$(MINE),--dut $(m)) $(if $(NEED),--need $(NEED)) $(if $(TIMEOUT),--timeout $(TIMEOUT)) $(TB)

ex-bughunt: | $(B)
	@$(PY) judge.py $(if $(SOL),--timeout 300) $(EXDIR)/bughunt

lint-all:
	@for f in golden/ptimer.sv golden/ptimer_b.sv $(NOS:%=bugs/%.sv); do $(VERILATOR) $(VLFLAGS) --top-module ptimer $$f && echo "$$f  没有警告" || exit 1; done

spec-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_spec -o $(B)/spec_$*.vvp golden/ptimer.sv spec/tb_spec.sv)
	$(VVP) -n $(B)/spec_$*.vvp +fig=$*

# 两份设计的模块名都叫 ptimer，要放进同一个仿真，先各改一个名字
trace-%: | $(B)
	@sed 's/^module ptimer /module ptimer_good /' golden/ptimer.sv > $(B)/good_$*.sv
	@sed 's/^module ptimer /module ptimer_bad /' bugs/$*.sv > $(B)/bad_$*.sv
	$(call iv,$(IVFLAGS) -s tb_trace -o $(B)/trace_$*.vvp $(B)/good_$*.sv $(B)/bad_$*.sv golden/tb_trace.sv)
	$(VVP) -n $(B)/trace_$*.vvp +no=$*

depth: | $(B)
	@$(PY) golden/depth.py

# 同一个问题换几个求解引擎，每个最多用 LIMIT 秒处理器时间
engines: | $(B)
	@$(PY) golden/engines.py $(or $(LIMIT),30)

# 证明两份正确的设计和参考模型永远一样。两份设计的模块名都叫 ptimer，先各改一个名字
same: | $(B)
	@sed 's/^module ptimer /module ptimer_a /' golden/ptimer.sv > $(B)/ptimer_a.sv
	@sed 's/^module ptimer /module ptimer_b /' golden/ptimer_b.sv > $(B)/ptimer_b.sv
	$(SBY) -f -d $(B)/same golden/same.sby

specs: $(FIGS:%=spec-%)
traces: $(NOS:%=trace-%)

check: | $(B)
	@$(PY) golden/make_bugs.py --check
	@$(MAKE) -s lint-all > $(B)/lint.log 2>&1 || { cat $(B)/lint.log; exit 1; }
	@echo "PASS  14 个版本的静态检查都没有警告"
	@$(MAKE) -s specs > $(B)/specs.log 2>&1 || { cat $(B)/specs.log; exit 1; }
	@$(MAKE) -s traces > $(B)/traces.log 2>&1 || { cat $(B)/traces.log; exit 1; }
	@grep -c "^PASS  trace" $(B)/traces.log | sed 's/^/PASS  违反规格的证据，份数：/'
	@$(MAKE) -s same > $(B)/same.log 2>&1 || { cat $(B)/same.log; exit 1; }
	@echo "PASS  两份正确的设计和参考模型永远一样（归纳证明）"
	@$(MAKE) -s judge TB=naive/tb_naive.sv NEED=2 TIMEOUT=300
	@$(MAKE) -s judge TB=sol/cocotb/test_model.py NEED=12 TIMEOUT=300
	@$(MAKE) -s ex-bughunt SOL=1
	@echo "CHECK PASS：bughunt"
