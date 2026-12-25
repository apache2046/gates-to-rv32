# 项目 1：七段显示计算器。
#   make ex-calc            验收：ex/ 里的全部 .sv（tb_ 开头的除外）一起编译，262144 种输入全部试一遍，再做静态检查，最后查有没有锁存器
#   make grade-calc         同样的验收，并且把结果记到网页上
#   make unit-bin2bcd       只测二进制变十进制。模块叫 bin2bcd，端口照 tb_bin2bcd.sv 里的写
#   make unit-seg7          只看七段译码。模块叫 seg7，把 16 个编号点亮的样子画出来
#   make lint-calc          只做静态检查
#   make size               用了多少查找表，哪一块最大，最长的路经过哪几块
#   make arrive NET=名字    内部的一组线，每一位几级以后算出来，后面还有几级。不写 NET 就是 u_arith.mag
#     以上各条后面加 SOL=1，换成参考设计 sol/
#   make bug-1 … bug-7      验收七份写错的设计，练习看报告找错。写错的那个模块在 bugs/1/ … bugs/7/
#   make bugs               七份依次验收，只打印没有通过的那几条
#   make size-bcd           二进制变十进制的两种写法，比大小
#   make check              参考设计通过全部检查，七份写错的都会被抓住
EX = calc
include ../common.mk

FILES = $(filter-out $(EXDIR)/tb_%,$(wildcard $(EXDIR)/*.sv))

ex-calc: ex-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_calc -o $(B)/calc.vvp $(FILES) ex/tb_calc.sv)
	$(call vv,$(B)/calc.vvp)
	@$(VERILATOR) $(VLFLAGS) --top-module calc $(FILES) && echo "PASS  calc：静态检查没有警告（R8）"
	@$(YOSYS) -q -p "read_verilog -sv $(FILES); hierarchy -top calc; proc; flatten; select -assert-none t:*dlatch*" > $(B)/latch.log 2>&1 \
	  && echo "PASS  calc：综合出来没有锁存器（R8）" || { grep -E "ERROR|Warning: Latch" $(B)/latch.log; echo "FAIL  calc：综合没有通过，多半是有锁存器（R8），看上面点了哪个信号的名"; exit 1; }

unit-bin2bcd unit-seg7: unit-%: | $(B)
	$(call iv,$(IVFLAGS) -s tb_$* -o $(B)/$*.vvp $(or $(DUT),$(FILES)) tb_$*.sv)
	$(call vv,$(B)/$*.vvp)

lint-calc:
	$(VERILATOR) $(VLFLAGS) --top-module calc $(FILES)

size:
	@$(PY) size.py calc $(FILES)

arrive:
	@$(PY) arrive.py calc $(or $(NET),u_arith.mag) $(FILES)

size-bcd:
	@for f in sol/bin2bcd.sv alt/bin2bcd_div.sv; do echo "$$f"; $(PY) size.py bin2bcd $$f; done

# bugs/N/ 里只有写错的那一个模块，其余的用参考设计里的
WRONG = $(wildcard bugs/$*/*.sv)
bug-%: | $(B)
	$(if $(WRONG),,$(error 没有第 $* 份))
	$(call iv,$(IVFLAGS) -s tb_calc -o $(B)/bug_$*.vvp $(WRONG) $(filter-out $(addprefix sol/,$(notdir $(WRONG))),$(wildcard sol/*.sv)) ex/tb_calc.sv)
	$(call vv,$(B)/bug_$*.vvp)

.PHONY: size arrive size-bcd bugs units
bugs: | $(B)
	@for n in $(sort $(notdir $(wildcard bugs/*))); do \
	  if $(MAKE) -s bug-$$n > $(B)/bug_$$n.log 2>&1; then echo "FAIL  bugs/$$n 没有被抓住"; exit 1; fi; \
	  grep -q "^FAIL  calc：通过了" $(B)/bug_$$n.log || { cat $(B)/bug_$$n.log; exit 1; }; \
	  echo "bug-$$n"; grep " 错 [0-9]* 组。" $(B)/bug_$$n.log; done
units: | $(B)
	@{ $(MAKE) -s lint-calc unit-bin2bcd unit-seg7 SOL=1 && $(MAKE) -s unit-bin2bcd DUT=alt/bin2bcd_div.sv && $(MAKE) -s size arrive SOL=1; } > $(B)/units.log 2>&1 \
	  && echo "PASS  参考设计的静态检查和单元测试" || { cat $(B)/units.log; exit 1; }
check: bugs units
