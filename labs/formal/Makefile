# 形式验证。目标的通用含义见 ../common.mk 开头，这里另有：
#   make sim-lock                             用随机字节去碰密码锁；PLUS=+k=651386ce 直接用给定的四个字节开锁
#   make sim-random PLUS=+mix                 FIFO 的随机测试；DUT=bugs/fifo_lap.sv 换成有错的版本
#   make fv-naive | fv-open                   让求解器找密码：断言写得太急 | 写对了
#   make replay                               把求解器找到的反例放回 Icarus 里跑一遍
#   make smt-puzzle | smt-unroll              不经过 Yosys，直接把式子交给 z3
#   make fv-TASK                              fifo.sby 里的任务：bmc induct prove pdr cover lap full32 push elseif easy_cover
#   make sizes                                同一个证明，换几种深度和位宽再各做一遍
#   make easy                                 一句图省事的假设，藏住了几个错误
#   make cnt-bmc | cnt-induct | cnt-inv | cnt-safe    小计数器；cnt-table 把归纳深度从 1 加到 8
#   make ram-native | ram-slang | ram-attr_native | ram-attr_slang    只盯一个地址的存储器证明：两种写法 × 两种前端
#   make mul-whole | mul-cut                  带乘法器的流水线：原样证明 | 把乘法器切断再证明
#   make eqy-alu_naive | eqy-alu | eqy-alu_bad | eqy-alu_synth | eqy-add | eqy-add_bad    等价性检查
#   make matrix                               四个错误 × 随机测试和有界检查
#   make seq-k K=3                            序列检测器用归纳深度 K 证明（用参考答案）
#   make engines | scale                      量求解时间，要十几分钟，结果存进 *.json；engines-show、scale-show 只打印
# 求解器默认最多同时开 2 个进程，机器空闲可以多给：make JOBS=8 …
OWN_CHECK = 1
JOBS     ?= 2
EX        = cex2tb seq101_fv mutant rr_fair skid_fv
include ../common.mk

# tb_random.sv 测的是 fifo，不是 random.sv
sim-random: src = $(if $(DUT),$(DUT),fifo.sv)

# 运行 sby：$(call fv,目录名,文件和任务)。完整的输出在 build/目录名.log，屏幕上只留结论。找到反例时退出码是 2
define fv
	@echo "sby -f -d $(B)/$(strip $(1)) $(strip $(2))"; $(SBY) -f -j $(JOBS) -d $(B)/$(strip $(1)) $(2) > $(B)/$(strip $(1)).log 2>&1; rc=$$?; \
	sed -n -e 's/^SBY *[0-9:]* *\[[^]]*\] *//p' $(B)/$(strip $(1)).log | grep -E "^summary: |^DONE|ERROR" | grep -vE "Elapsed|did not produce|^summary: engine_0" | sed -e 's/^summary: *//'; exit $$rc
endef

fv-naive fv-open: fv-%: | $(B)
	$(call fv,lock_$*,lock.sby $*)
fv-%: | $(B)
	$(call fv,fv_$*,fifo.sby $*)
cnt-bmc cnt-induct cnt-inv cnt-safe: cnt-%: | $(B)
	$(call fv,cnt_$*,cnt.sby $*)
ram-native ram-slang ram-attr_native ram-attr_slang: ram-%: | $(B)
	$(call fv,ram_$*,ram.sby $*)
mul-whole mul-cut: mul-%: | $(B)
	$(call fv,mul_$*,mulpipe.sby $*)
cnt-table: | $(B)
	@$(PY) induct_table.py

replay: %: fv-replay-ready | $(B)
	$(call iv,-g2012 -DFORMAL -s testbench -o $(B)/replay.vvp $(B)/lock_open/engine_0/trace_tb.v lock.sv)
	$(VVP) -n $(B)/replay.vvp +vcd=$(B)/replay.vcd
.PHONY: fv-replay-ready
fv-replay-ready:
	@test -f $(B)/lock_open/engine_0/trace_tb.v || $(MAKE) -s fv-open > /dev/null || true

smt-%:
	z3 $*.smt2

easy: | $(B)
	@$(PY) easy.py
matrix: | $(B)
	@$(PY) matrix.py
sizes: | $(B)
	@$(PY) sizes.py

# 等价性检查：找到差别时，把那组输入和两边的输出打印出来
eqy-%: | $(B)
	@echo "eqy -f -d build/eqy_$* eq/$*.eqy"; cd eq && eqy -f -j $(JOBS) -d ../$(B)/eqy_$* $*.eqy > ../$(B)/eqy_$*.log 2>&1; rc=$$?; cd ..; \
	sed -n -e 's/^EQY *[0-9:]* *\[[^]]*\] *//p' $(B)/eqy_$*.log | grep -E "^(Successfully|Failed)|^DONE|ERROR"; exit $$rc
eqy-cex:
	@$(PY) cex.py $(B)/eqy_alu_bad/strategies/alu.y/smt/alu.y/engine_0/trace.vcd gold.a=a gold.b=b gold.op=op:b gold.y=改写前 gate.y=改写后

K ?= 6
seq-k: | $(B)
	@$(PY) seq_k.py $(K)

engines: | $(B)
	@$(PY) engines.py
engines-show:
	@$(PY) engines.py --show
scale: | $(B)
	@$(PY) scale.py
scale-show:
	@$(PY) scale.py --show

$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

# 全部检查：该通过的都通过，该被抓住的都被抓住
LINT = lock cnt fifo fifo_chk seq101 arb_rr skid2 uart_tx ram mulpipe
check: $(B) $(addprefix lint-,$(LINT)) solutions
	@for t in "sim-lock PLUS=+k=651386ce" "sim-random PLUS=+mix" fv-bmc fv-prove fv-pdr fv-cover cnt-bmc cnt-inv cnt-safe ram-native ram-slang mul-cut eqy-alu eqy-alu_synth eqy-add smt-puzzle smt-unroll replay; do \
	  $(MAKE) -s $$t > $(B)/pos.log 2>&1 && echo "ok    通过：make $$t" || { cat $(B)/pos.log; echo "FAIL  make $$t"; exit 1; }; done
	@for t in fv-open fv-lap fv-full32 fv-push fv-elseif fv-easy_cover fv-induct cnt-induct ram-attr_slang eqy-alu_naive eqy-alu_bad eqy-add_bad "sim-lock PLUS=+k=651386cf" "sim-random PLUS=+mix DUT=bugs/fifo_lap.sv"; do \
	  if $(MAKE) -s $$t > $(B)/neg.log 2>&1; then echo "FAIL  应当失败却通过了：make $$t"; exit 1; else echo "ok    抓住了：make $$t"; fi; done
	@$(MAKE) -s easy && $(MAKE) -s cnt-table && echo "CHECK PASS：formal"
