# 断言：把规矩写成代码。目标的通用含义见 ../common.mk 开头，这里另有：
#   make sim-cnt10 DUT=bugs/cnt10_ten.sv      设计里的立即断言抓住越界（vsim-cnt10 换成 Verilator）
#   make random CHK=1 PLUS=+mix DUT=…         FIFO 随机测试，CHK=1 挂上断言检查器 fifo_chk（vrandom 换成 Verilator）
#   make area                                 断言会不会变成电路：留着和去掉，各占多少逻辑单元
#   make early                                四个错误版本 × 40 个种子：断言和 scoreboard 谁先发现
#   make sample | vsample                     立即断言和并发断言各看到哪一刻的值（Icarus | Verilator）
#   make sva BAD=hold | data                  并发断言写的两条规矩，各违反一次
#   make vacuous PLUS="+bad +ready=100"       三条写法不同的断言，哪几条是空洞的
#   make recipes DUT=bugs/recipes_off1.sv     十二条规矩的 SVA 写法和寄存器写法逐周期对照
#   make support                              六种写法 × 四条路：哪件工具认哪种
#   make unsafe | audit                       Verilator 收下了却算错的写法：一个例子 | 四十种写法的对照表
#   make hs BAD=hold | data | reset | wait | x    完整的 hs_checker（vhs 换成 Verilator）；hs-catch 打印每一种犯规的对照表
#   make chain DUT=bugs/arb_nolock.sv NOCHK=1 用 bind 把 hs_checker 挂到一个小系统的每个接口上；chain-table 打印对照表
#   make hs-fv-fifo | skid | arb | skid_free | drop | reload | nolock   同一个 hs_checker 交给 SymbiYosys
#   make cost                                 量断言让仿真慢多少（结果存进 cost.json）
OWN_CHECK = 1
EX        = rules3 vacfix arb_chk uart_chk
include ../common.mk

CHKFLAG    = $(if $(CHK),-DCHECKER)
RANDOM_SRC = $(if $(DUT),$(DUT),fifo.sv) fifo_chk.sv tb_random.sv
BADPLUS    = $(if $(BAD),+bad=$(BAD)) $(if $(WAVE),+wave) $(PLUS)
tag        = $(if $(DUT),_$(basename $(notdir $(DUT))))

# 用 Verilator 编译：$(call vl,构建目录,编译参数和源文件)。共用的参数在 verilator.f 里，每一条都写了为什么。
# 编译命令不打印，因为编译过一次之后就不再重来；想看它，用 make -n
define vl
	@$(VERILATOR) -f verilator.f -Mdir $(B)/$(strip $(1)) $(2) > $(B)/$(strip $(1)).log 2>&1 || (cat $(B)/$(strip $(1)).log; false)
endef
# 仿真结束时 Verilator 会打印几行统计，这里用不着
QUIET = +verilator+quiet

# 运行编译好的仿真：$(call vr,程序和参数)。打开 cover 以后，每次仿真结束都会写一个 coverage.dat，这里让它去 build/，
# 免得和源文件混在一起。exec 是为了让仿真的退出码原样交给 make
define vr
	@echo "$(strip $(1))"; exec $(1) +verilator+coverage+file+$(B)/coverage.dat
endef

random: %: | $(B)
	$(call iv,$(IVFLAGS) $(CHKFLAG) -s tb_random -o $(B)/tb_random.vvp $(RANDOM_SRC))
	$(call vv,$(B)/tb_random.vvp $(PLUS))

vrandom: | $(B)
	$(call vl,v_random$(tag),$(CHKFLAG) --top-module tb_random $(RANDOM_SRC))
	$(call vr,$(B)/v_random$(tag)/sim $(QUIET) $(PLUS))

$(B)/early_%.vvp: bugs/fifo_%.sv fifo_chk.sv tb_random.sv | $(B)
	@$(IVERILOG) $(IVFLAGS) -DCHECKER -s tb_random -o $@ $^
early: $(addprefix $(B)/early_,$(addsuffix .vvp,lap full32 push elseif))
	@$(PY) early.py $(if $(ALL),--all)

sample: %: | $(B)
	$(call iv,$(IVFLAGS) -s tb_sample -o $(B)/tb_sample.vvp tb_sample.sv)
	$(VVP) -n $(B)/tb_sample.vvp
$(B)/v_sample/sim: tb_sample.sv | $(B)
	$(call vl,v_sample,--top-module tb_sample $^)
vsample: $(B)/v_sample/sim
	$(call vr,$(B)/v_sample/sim $(QUIET))

$(B)/v_sva/sim: hs_sva.sv tb_hs.sv | $(B)
	$(call vl,v_sva,-DSVA --top-module tb_hs $^)
sva: $(B)/v_sva/sim
	$(call vr,$(B)/v_sva/sim $(QUIET) $(BADPLUS))

$(B)/v_vacuous/sim: vacuous.sv tb_vacuous.sv | $(B)
	$(call vl,v_vacuous,--top-module tb_vacuous $^)
vacuous: $(B)/v_vacuous/sim
	$(call vr,$(B)/v_vacuous/sim $(QUIET) $(PLUS))

recipes: | $(B)
	$(call vl,v_recipes$(tag),--top-module tb_recipes $(if $(DUT),$(DUT),recipes.sv) tb_recipes.sv)
	$(call vr,$(B)/v_recipes$(tag)/sim $(QUIET) $(PLUS))

$(B)/v_unsafe/sim: unsafe.sv | $(B)
	$(call vl,v_unsafe,--top-module unsafe $^)
unsafe: $(B)/v_unsafe/sim
	$(call vr,$(B)/v_unsafe/sim $(QUIET))
audit: | $(B)
	@$(PY) audit.py $(SEED)
support: | $(B)
	@$(PY) support.py

hs: %: | $(B)
	$(call iv,$(IVFLAGS) -s tb_hs -o $(B)/tb_hs.vvp hs_checker.sv tb_hs.sv)
	$(call vv,$(B)/tb_hs.vvp $(BADPLUS))
$(B)/v_hs/sim: hs_checker.sv tb_hs.sv | $(B)
	$(call vl,v_hs,--top-module tb_hs $^)
vhs: $(B)/v_hs/sim
	$(call vr,$(B)/v_hs/sim $(QUIET) $(BADPLUS))

# 每一种犯规都要报出对应的那条断言：两个仿真器加 SymbiYosys。sby 找到反例时以非 0 退出，这里看的是日志
hs-catch: $(B)/v_hs/sim | $(B)
	@$(IVERILOG) $(IVFLAGS) -s tb_hs -o $(B)/tb_hs.vvp hs_checker.sv tb_hs.sv
	@$(SBY) -f --prefix $(B)/hsrc hs_src.sby > $(B)/hsrc.log 2>&1 || true
	@$(PY) hs_catch.py

# 小系统 chain = 仲裁器 → FIFO → skid buffer。DUT= 换掉其中同名的那个模块
part = $(if $(filter $(1)_%,$(basename $(notdir $(DUT)))),$(DUT),$(2))
CHAIN_SRC = $(call part,arb,arb_rr.sv) $(call part,fifo,fifo.sv) $(call part,skid,skid.sv) chain.sv tb_chain.sv
chain: | $(B)
	$(call vl,v_chain$(tag)$(if $(NOCHK),_nochk),--top-module tb_chain $(CHAIN_SRC) $(if $(NOCHK),,hs_checker.sv bind_hs.sv))
	$(call vr,$(B)/v_chain$(tag)$(if $(NOCHK),_nochk)/sim $(QUIET) $(PLUS))
chain-table: | $(B)
	@$(PY) chain_table.py

hs-fv-%: | $(B)
	@$(SBY) -f -d $(B)/hsfv_$* hs.sby $* > $(B)/hsfv_$*.log 2>&1; rc=$$?; \
	grep -E "failed assertion|DONE" $(B)/hsfv_$*.log | sed -e 's/^SBY *[0-9:]* *//'; exit $$rc

# 四道练习都要用 Verilator，由同一个裁判检查
$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR) $(B)

COST_none =
COST_sva  = -DSVA
COST_reg  = -DREG
COST_off  = -DREG --no-assert
$(B)/v_cost_%/sim: tb_cost.sv fifo.sv fifo_chk.sv hs_checker.sv cost.py | $(B)
	@$(VERILATOR) --binary --timing --assert $(COST_$*) -Wno-fatal --top-module tb_cost -Mdir $(B)/v_cost_$* -o sim fifo.sv fifo_chk.sv hs_checker.sv tb_cost.sv > $(B)/v_cost_$*.log 2>&1 || (cat $(B)/v_cost_$*.log; false)
cost: $(foreach t,none sva reg off,$(B)/v_cost_$(t)/sim)
	@$(PY) cost.py
cost-show:
	@$(PY) cost.py --show

# 断言会不会变成电路：同一个 cnt10，综合时留着断言和去掉断言（-noassert），放进 iCE40 各占多少逻辑单元
area: | $(B)
	@for f in "" -noassert; do \
	  $(YOSYS) -q -p "read_verilog -sv $$f cnt10.sv; synth_ice40 -top cnt10 -json $(B)/area$$f.json" && \
	  nextpnr-ice40 --hx8k --package ct256 --json $(B)/area$$f.json --pcf-allow-unconstrained --seed 1 --quiet --log $(B)/area$$f.log 2> /dev/null && \
	  echo "read_verilog -sv $${f:-         }  $$(grep -m1 'ICESTORM_LC:' $(B)/area$$f.log | sed -e 's,.*LC: *\([0-9]*\)/.*,\1,') 个逻辑单元"; done

# 全部检查：正确的版本都通过，每个错误版本都被抓住，四道练习的参考答案都通过
DESIGNS = fifo skid arb_rr cnt10
LINT    = $(DESIGNS) fifo_chk hs_checker chain
lint-chain: DEPS_chain = fifo.sv skid.sv arb_rr.sv
check: sim-cnt10 random $(addprefix lint-,$(LINT)) solutions
	@$(MAKE) -s random CHK=1 PLUS=+mix
	@$(MAKE) -s sva && $(MAKE) -s recipes && $(MAKE) -s hs-catch && $(MAKE) -s chain-table
	@for t in fifo skid arb; do $(MAKE) -s hs-fv-$$t || exit 1; done
	@for t in "sim-cnt10 DUT=bugs/cnt10_ten.sv" "random CHK=1 PLUS=+mix DUT=bugs/fifo_lap.sv" "random CHK=1 PLUS=+mix DUT=bugs/fifo_push.sv" \
	  "random CHK=1 PLUS=+mix DUT=bugs/fifo_full32.sv" "random CHK=1 PLUS=+mix DUT=bugs/fifo_elseif.sv" "sva BAD=hold" "sva BAD=data" \
	  "recipes DUT=bugs/recipes_off1.sv" hs-fv-drop hs-fv-reload hs-fv-nolock hs-fv-skid_free; do \
	  if $(MAKE) -s $$t > $(B)/neg.log 2>&1; then echo "FAIL  应当失败却通过了：make $$t"; exit 1; else echo "ok    抓住了：make $$t"; fi; done
	@echo "CHECK PASS：sva"
