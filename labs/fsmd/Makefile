# 状态机加数据通路。目标的含义见 ../common.mk 开头，这里另外有：
#   make sim-gcd N=8 PLUS="+a=48 +b=36"    换一种位宽，只做指定的一道（mulseq、divseq 也可以）
#   make sim-caller GCD=alt/gcd_hold.sv    换一份 gcd，看派活的一方还对不对
#   make inv-mulseq                        每个周期检查一次乘法器的不变量
#   make sim-mulsys CPB=104                串口乘法器换一种分频；TX= RX= MUL= 换掉它的一个零件
#   make diff-mulsys DUT=bugs/case1.sv     好的和坏的各仿真一遍，找出两份波形第一处不同（别的设计也可以）
#   make hard-uart_rx                      接收器的验收测试台：七种分频，速率偏差、干扰、断线、复位混在一起
#   make mutate-uart_rx                    把 uart_rx.sv 改坏十几次，看两个测试台各抓得住几处
#   python3 rxsweep.py                     接收器能容忍多大的速率偏差（十几秒）
DESIGNS = gcd caller mulseq mulk divseq isqrt uart_rx mulsys
EX      = popcount smul uart_rx_par sdiv hunt1 hunt2 hunt3 hunt4
DEPS_caller  = $(or $(GCD),gcd.sv)
DEPS_uart_rx = ../fsm/uart_tx.sv
DEPS_mulsys  = $(or $(RX),uart_rx.sv) $(or $(MUL),mulseq.sv) $(or $(TX),../fsm/uart_tx.sv)
include ../common.mk

# N=、CPB= 换掉测试台里的参数
IVFLAGS += $(if $(N),-P tb_$*.N=$(N)) $(if $(CPB),-P tb_$*.CPB=$(CPB))

hard-uart_rx: | $(B)
	$(call iv,$(IVFLAGS) -s tb_uart_rx_hard -o $(B)/tb_uart_rx_hard.vvp $(or $(DUT),uart_rx.sv) tb_uart_rx_hard.sv)
	$(call vv,$(B)/tb_uart_rx_hard.vvp $(PLUS))

mutate-uart_rx: | $(B)
	$(PY) ../fsm/mutate.py uart_rx.sv uart_rx.mut sim-uart_rx hard-uart_rx

inv-mulseq: | $(B)
	$(call iv,$(IVFLAGS) -s tb_mulinv -o $(B)/tb_mulinv.vvp $(or $(DUT),mulseq.sv) tb_mulinv.sv)
	$(call vv,$(B)/tb_mulinv.vvp $(PLUS))

diff-%: | $(B)
	@$(MAKE) -s sim-$* DUT= TX= RX= MUL= GCD= > $(B)/diff.log 2>&1 || { cat $(B)/diff.log; exit 1; }
	@mv $(B)/$*.vcd $(B)/$*_good.vcd
	@$(MAKE) -s sim-$* > $(B)/diff.log 2>&1 || true
	@$(PY) wavediff.py $(B)/$*_good.vcd $(B)/$*.vcd

# ── make check 除了通常的几项，还要：换一种写法的版本通过同样的测试，写错的版本一个也不放行 ──
ALTS = gcd:alt/gcd_one mulseq:alt/mulseq_half mulseq:alt/mulseq_1cycle divseq:alt/divseq_1cycle uart_rx:alt/uart_rx_16x
BUGS = gcd:DUT=bugs/gcd_zero gcd:DUT=bugs/gcd_swap mulseq:DUT=bugs/mulseq_noclr mulseq:DUT=bugs/mulseq_short mulseq:DUT=bugs/mulseq_trunc \
       mulk:DUT=bugs/mulk_shift1 divseq:DUT=bugs/divseq_gt mulsys:DUT=bugs/case1 mulsys:TX=bugs/case2 isqrt:DUT=bugs/case3 caller:GCD=alt/gcd_hold
.PHONY: alts bugs-caught
check: hard-uart_rx inv-mulseq alts bugs-caught

alts: | $(B)
	@for p in $(ALTS); do $(MAKE) -s sim-$${p%%:*} DUT=$${p##*:}.sv > $(B)/alt.log 2>&1 && echo "PASS  $${p##*:}.sv" || { cat $(B)/alt.log; exit 1; }; done
	@$(MAKE) -s sim-caller GCD=alt/gcd_4phase.sv DUT=alt/caller_4phase.sv > $(B)/alt.log 2>&1 && echo "PASS  alt/gcd_4phase.sv" || { cat $(B)/alt.log; exit 1; }

bugs-caught: | $(B)
	@for p in $(BUGS); do if $(MAKE) -s sim-$${p%%:*} $${p##*:}.sv > $(B)/bug.log 2>&1; then echo "FAIL  测试台放过了 $${p##*:}.sv"; exit 1; else echo "抓住  $${p##*=}.sv"; fi; done
