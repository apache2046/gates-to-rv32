# C 扩展：16 位的指令。通用的目标（sim- lint- wave- synth- …）见 ../common.mk 开头
#   make what | why | regs | size      指令普查，见 census.py
#   make rvc                           展开器：65536 种编码穷举；DUT=… 换一份
#   make gnu                           标准答案自己靠得住吗：和 GNU 的反汇编器比
#   make sim-align                     取指对齐：长短指令随机地排，随机地跳；DUT=bugs/align_… 换一份写错的
#   make view-mix                      prog/mix.s 在 core_sys 上的时空图。C=配置 AT=标号:第几次 T=看几个周期 LAT=存储器的 latency BUG=…
#   make fault                         指令的后一半在存储器外面：异常里记下的是哪个地址；BUG=fetch__faulthi 换一份写错的
#   make worth                         rv32im 和 rv32imc 在同一颗核上：I-cache 的 miss 和周期（要编译十二份，几分钟）
#   make fpga-core                     放进 ECP5：没有 C、有 C、有 C 但保留展开器的边界，各布线 3 次（几分钟）
#   make area                          没有 C、有 C 的核，和展开器自己，用 sky130 的标准单元综合（两分钟）
DESIGNS = align
EX      = hand fits rvc align hunt zcb
OWN_CHECK = 1
include ../common.mk

.PHONY: what why regs size rvc gnu fault worth fpga-core area check
what why regs size: | $(B)
	@$(PY) census.py $@ $(P)

PKG = ../../cpu/sys/rtl/sys_pkg.sv
rvc: | $(B)
	$(call iv,$(IVFLAGS) -s tb_rvc -o $(B)/tb_rvc.vvp $(PKG) $(or $(DUT),../../cpu/sys/rtl/rvc.sv) tb_rvc.sv)
	$(call vv,$(B)/tb_rvc.vvp)
	@$(PY) rvctable.py judge $(B)/rvc.out
gnu: | $(B)
	@$(PY) rvctable.py gnu

C ?= ideal,C_EXT=1
T ?= 24
view-%: | $(B)
	@$(PY) ../mext/sysview.py prog/$*.s --config $(C) $(if $(AT),--at $(AT)) --n $(T) $(if $(BUG),--bug $(BUG)) $(if $(LAT),-- --lat $(LAT))
fault: | $(B)
	@$(PY) fault.py $(if $(BUG),--bug $(BUG))
worth: | $(B)
	@$(PY) worth.py $(P)
fpga-core: | $(B)
	@$(PY) ../mext/fpga.py --core off_fastmul off_fastmul,C_EXT=1 --seeds 3
	@$(PY) keep.py
area:
	@cd ../.. && $(PY) tools/asic.py compare cext_off cext_on cext_rvc --table labs/cext/designs.txt

# ── 练习 ──
$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

check: | $(B)
	@$(MAKE) -s sim-align lint-align rvc gnu
	@$(MAKE) -s solutions
	@echo "CHECK PASS：cext"
