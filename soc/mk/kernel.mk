# 小内核（kernel/）的规则。程序的名字都以 k 开头，用法和别的程序一样：
#   make iss-ksched                   只在模拟器上跑
#   make run-ksched LOCKSTEP=1        在芯片上跑，逐条对照
#   make line-ksched                  在芯片上跑，画出每个任务什么时候在运行；FROM=、TO= 只看一段（周期）
#   make ps-ksched AT=60000           在模拟器上跑这么多条指令就停下，看每个任务在哪里、在等什么
#   make lat-ksched                   在芯片上跑，统计每一次定时器中断等了多久、花了多久
#   make parts-ksched                 挑一次抢占，把每个周期记到内核的某一步名下
#   make run-kstress BUG=switch__s11  换上一份写错的文件：kernel/bugs/switch__s11.S 顶替 kernel/switch.S
#   make torture                      每一种错误 × 每一个测试程序，看谁抓得到谁
#   make run-kfreertos LOCKSTEP=1     官方的 FreeRTOS 内核。先要 python3 tools/setup_freertos.py
KDEMOS = ksched krace kprint kinvert kover kuser kcost ksweep kshell kstress
# 内核有自己的 trap 入口，所以不要 sw/lib/trap.S；别的库函数照用
KLIB  := $(filter-out %/trap.S %/syscalls.c,$(wildcard sw/lib/*.S sw/lib/*.c))
KBUG   = $(if $(BUG),$(or $(wildcard kernel/bugs/$(BUG).*),$(error 没有 kernel/bugs/$(BUG).*)))
KREAL  = kernel/$(firstword $(subst __, ,$(BUG)))$(suffix $(KBUG))
kfiles = $(patsubst $(if $(BUG),$(KREAL),-),$(KBUG),$(addprefix kernel/,$(1)))
KSRC   = $(call kfiles,entry.S switch.S kernel.c sync.c user.c check.c)

define KRULE
LIBSRC_$(1) = $$(KLIB)
SRC_$(1)    = kernel/demos/$(1).c $$(KSRC)
DEFS_$(1)   = -Ikernel
endef
$(foreach n,$(KDEMOS),$(eval $(call KRULE,$(n))))
# kstress 把 check.c 也编译进去，每次换人之前检查内核的数据；NOCHECK=1 不要它
DEFS_kstress = -Ikernel $(if $(NOCHECK),,-DCHECK)
SRC_kstress  = kernel/demos/kstress.c kernel/regtest.S $(KSRC)

# 第一步、第二步还没有内核，只用到 switch.S。第二步的处理函数是自己的，不要库里那一套（lib/irq.c）
SRC_kcoop        = kernel/demos/kcoop.c $(call kfiles,switch.S)
SRC_kpreempt     = kernel/demos/kpreempt.c $(call kfiles,switch.S preempt_entry.S)
LIBSRC_kpreempt  = $(filter-out %/irq.c,$(KLIB))
LINEOPT_kpreempt = --names main,A,B

# 没有人坐在键盘前面也能跑：照剧本来（KEYS= 换成真的键盘）
KKEYS  = $(if $(filter command,$(origin KEYS)),$(KEYS),kernel/demos/kshell.keys)
PLUS_kshell   = $(if $(KKEYS),--script $(KKEYS))
ISSOPT_kshell = $(if $(KKEYS),--script $(KKEYS))

# ── 官方的 FreeRTOS ──  源代码在 .tools/freertos/，由 tools/setup_freertos.py 下载，不随课程分发
FREERTOS = $(ROOT)/.tools/freertos
FRPORT   = $(FREERTOS)/portable/GCC/RISC-V
SRC_kfreertos  = $(if $(wildcard $(FREERTOS)/tasks.c),kernel/freertos/kfreertos.c $(addprefix $(FREERTOS)/,tasks.c queue.c list.c) $(FRPORT)/port.c $(FRPORT)/portASM.S,\
	$(error 还没有下载 FreeRTOS，先在课程的根目录里运行 python3 tools/setup_freertos.py))
DEFS_kfreertos = -Ikernel/freertos -I$(FREERTOS)/include -I$(FRPORT) -I$(FRPORT)/chip_specific_extensions/RISCV_MTIME_CLINT_no_extensions

# ── 从外面看 ──
line-%: elf-%
	@sim=`$(BUILDSIM)` && $(PY) kernel/ktool.py line $(B)/$*.elf --sim $$sim $(if $(FROM),--from $(FROM)) $(if $(TO),--to $(TO)) $(LINEOPT_$*) $(LINEOPT) -- $(PLUS_$*) $(PLUS)

lat-% parts-%: elf-%
	@sim=`$(BUILDSIM)` && $(PY) kernel/ktool.py $(firstword $(subst -, ,$@)) $(B)/$*.elf --sim $$sim $(LATOPT) -- $(PLUS_$*) $(PLUS)

ps-%: elf-%
	@$(PY) kernel/ktool.py ps $(B)/$*.elf --at $(or $(AT),100000) -- $(ISSOPT_$*) $(ISSOPT)

torture:
	@$(PY) kernel/torture.py $(TORTURE)

# 网页上分步演示的数据：换一次人，一条指令一条指令地记
steps: elf-kcoop elf-kpreempt
	@$(PY) kernel/steps.py $(STEPFLAGS) $(B)/kcoop.elf $(B)/kpreempt.elf
.PHONY: torture steps

# ── 练习 ──  soc/ex/ 里的骨架，soc/sol/ 里的答案；都在芯片上跑，swtch 自己带检查程序，pmpmatch 是一块硬件
EX  += stackuse drift swtch deadlock timeout pmpmatch
KEX  = stackuse drift deadlock timeout
$(addprefix ex-,$(KEX)): ex-%:
	@$(MAKE) -s run-ex_$* APP="ex/tb_$*.c $(EXDIR)/$*.c $(KSRC)" LIBSRC_ex_$*="$(KLIB)" DEFS="-Ikernel -Iex" PLUS="--max 60M" $(EXPASS)
ex-swtch:
	@$(MAKE) -s run-ex_swtch APP="ex/tb_swtch.c $(EXDIR)/swtch.S" PLUS="--max 2M" $(EXPASS)
ex-pmpmatch: | $(B)
	$(call iv,$(IVFLAGS) -s tb_pmpmatch -o $(B)/ex_pmpmatch.vvp $(EXDIR)/pmpmatch.sv ex/tb_pmpmatch.sv)
	$(call vv,$(B)/ex_pmpmatch.vvp)

# ── make check ──
APPS   += kcoop kpreempt ksched krace kinvert kuser kcost ksweep kshell kstress
CHECKS += kernel-check
kernel-check: | $(B)
	@$(PY) kernel/torture.py --check
