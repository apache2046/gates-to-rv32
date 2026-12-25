# 分支预测。通用的目标（lint- synth- …）见 ../common.mk 开头
#   make mix | bias                    九个程序里的分支：占多少、成立多少、每条分支有多偏心
#   make show P=程序 N=几条            最常执行的几条分支，各自最近 40 次的去向
#   make context P=fib K=4             最常执行的那条分支，按前面几次分支的去向分开统计
#   make sizes                         表从 4 项到 4096 项
#   make predict [ONLY=twobit,gshare]  Python 写的各种预测器，在真实的分支记录上各猜错多少
#   make dir-twobit P=程序             twobit.sv 和 Python 的 twobit 处理同一份记录，猜错的次数应当一样；DUT=… 换一份
#   make front | btb P=程序 | stack P=程序    整套预测器（方向、BTB、返回地址栈）的 Python 模型，见 front.py
#   make view-loop                     prog/loop.s 在 core_sys 上的时空图；C=配置，例如 C=ideal,BPRED=2，别的见 ../mext/Makefile
#   make wild                          换上一个随机乱猜的预测器：只许变慢，不许出错
#   make startup                       计数器从 1024 个加到 4096 个，divide 反而更差：一个对照实验
#   make rtl [P=程序]                  同一批程序在 core_sys 上实测，预测器 KIND 0 – 3（要编译四份，几分钟）
#   make compare                       实测的次数和 front.py 的并排放
#   make fpga-core                     四种预测器的 core_sys 放进 ECP5，各布线 7 次（十来分钟）
#   make slow                          练习 slow：ex/slow.sv 和原来那一份各猜错几次
EX      = hand fool gshare slow mix early
OWN_CHECK = 1
include ../common.mk

P ?= coremark
N ?= 8
.PHONY: mix bias show context sizes wild startup predict front btb stack rtl compare fpga-core slow check
mix bias: | $(B)
	@$(PY) brtrace.py $@
show: | $(B)
	@$(PY) brtrace.py show $(P) $(N)
context: | $(B)
	@$(PY) brtrace.py context $(P) $(or $(K),4)
sizes: | $(B)
	@$(PY) predict.py --sizes --programs $(P)
predict: | $(B)
	@$(PY) predict.py $(if $(ONLY),--only $(ONLY)) $(if $(FILE),--file $(FILE))
dir-%: | $(B)
	@$(PY) predict.py --only $* --programs $(P) --wrong
	$(call iv,$(IVFLAGS) -s tb_dir -o $(B)/dir_$*.vvp $(or $(DUT),$*.sv) tb_dir.sv)
	$(call vv,$(B)/dir_$*.vvp +trace=$(B)/$(P).br)
front: | $(B)
	@$(PY) front.py kinds
btb stack: | $(B)
	@$(PY) front.py $@ $(P)
C ?= ideal
T ?= 16
view-%: | $(B)
	@$(PY) ../mext/sysview.py prog/$*.s --config $(C) $(if $(AT),--at $(AT)) --n $(T)
wild: | $(B)
	@$(PY) wild.py
startup: | $(B)
	@$(PY) clear.py
rtl: | $(B)
	@$(PY) rtl.py $(if $(filter command line,$(origin P)),$(P))
compare: | $(B)
	@$(PY) rtl.py --compare $(if $(filter command line,$(origin P)),$(P))
# 和 make rtl 是同一颗核：ideal 就是带两块 16 KB 的 cache
IDEAL = off_fastmul,IC_BYTES=16384,DC_BYTES=16384
fpga-core: | $(B)
	@$(PY) ../mext/fpga.py --core $(IDEAL),BPRED=0 $(IDEAL),BPRED=1 $(IDEAL),BPRED=2 $(IDEAL),BPRED=3 --seeds 7

# ── 练习 ──
slow: | $(B)
	@$(PY) judge.py slow ex --show
$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

check: | $(B)
	@$(PY) brtrace.py mix > $(B)/check_mix.log
	@$(MAKE) -s dir-twobit
	@$(MAKE) -s solutions
	@echo "CHECK PASS：bpred"
