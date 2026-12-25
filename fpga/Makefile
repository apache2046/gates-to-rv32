# FPGA 一部的总目录。每个实验有自己的文件夹、自己的 Makefile，开头几行列着能做什么：
#   mini/    自己写一块最小的 FPGA，把电路装进去
#   cell/    一个逻辑单元、一根连线在真的芯片里长什么样
#   style/   这样写，得到什么：三个系列的资源对照
#   fir/     一个滤波器，三种接法：延迟、资源、频率
#   soc/     整个系统放进 FPGA：资源、门级仿真、平面图
#   pnr/     布局布线：怎样摆，报告怎样读，改动是不是真的有用
#   board/   三块板子的顶层、引脚、位流
#   la/      片上逻辑分析仪录下的波形，和仿真器对照
#   chips/   几种芯片的平面图（数据）
# 这个目录里只有练习：
#   make ex-NAME              检查 ex/ 里的练习；SOL=1 检查 sol/ 里的参考答案
#   make check                全部参考答案
EX = lutinit brams mystery onemul carrycell histogram firsym \
     readpnr verdict perm halfcycle queue4 \
     pins diagnose baud nthtrig rlecap
OWN_CHECK = 1
include ../labs/common.mk

DEPS_ex_mystery   = ex/mystery_net.v
DEPS_ex_carrycell = mini/mini_cell.sv

ex-brams: | $(B)
	@$(PY) ex/brams.py $(EXDIR)/brams.txt

# 这两道先看功能，再看大小：用了多少资源由 Yosys 数
LIMIT_onemul    = "MULT18X18D == 1" "LUT <= 300"
LIMIT_histogram = "DP16KD == 1" "TRELLIS_FF <= 80" "LUT <= 200"
LIMIT_queue4    = "TRELLIS_FF <= 10" "LUT <= 330"
ex-onemul ex-histogram ex-queue4: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp $(PLUS))
	@$(PY) ex/limit.py $(EXDIR)/$*.sv $(LIMIT_$*)

# 滤波器：和 fir/ 里的三种接法用同一个测试台、同一个 Python 模型，再数乘法块
LIMIT_firsym    = "MULT18X18D <= 8" "LUT <= 1200"
ex-firsym: | $(B)
	@$(PY) fir/model.py $(B)
	$(call iv,$(IVFLAGS) -DDUT=firsym -s tb_fir -o $(B)/ex_firsym.vvp $(EXDIR)/firsym.sv fir/tb_fir.sv)
	$(call vv,$(B)/ex_firsym.vvp +dir=$(B) $(PLUS))
	@$(PY) ex/limit.py $(EXDIR)/firsym.sv $(LIMIT_firsym)

# 时序一章：读报告、写检验、把半个周期的路改掉、让晚到的信号少管一点事
ex-readpnr:
	@$(PY) ex/readpnr.py $(EXDIR)/readpnr.txt
ex-verdict:
	@$(PY) ex/verdict.py $(EXDIR)/verdict.txt
ex-perm:
	@$(PY) ex/tb_perm.py $(EXDIR)/perm.py
ex-halfcycle: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/ex_$*.vvp $(EXDIR)/$*.sv ex/tb_$*.sv)
	$(call vv,$(B)/ex_$*.vvp $(PLUS))
	@! grep -q "^FAIL" $(B)/vvp_$*.log
	@$(PY) ex/speed.py $(EXDIR)/$*.sv $(SPEED_$*)
SPEED_halfcycle = 150

# 上板一章：引脚、诊断、波特率；触发计数和压缩采样用一般的规则
ex-pins: | $(B)
	@$(PY) ex/pins.py $(EXDIR)/pins.pcf
ex-diagnose ex-baud: ex-%:
	@$(PY) ex/$*.py $(EXDIR)/$*.txt

check: $(B) solutions
	@echo "CHECK PASS：fpga"
