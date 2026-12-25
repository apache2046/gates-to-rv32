# 项目：做一台游戏机（贪吃蛇）
#   make ex-snake            编译 ex/snake/ 里全部的 .c，在芯片上跑录好的按键，逐帧验收；SOL=1 换成参考答案
#   make snake-shots         把其中几帧存成 PNG：build/snake-0010.png …；SHOTS=10,60-64 自己挑
#   make snake-bugs          拿几份写错的程序去验收，看报告；一份一份看用 make ex-snake BUG=bugs/snake/1
# 想用 DMA、PWM 之类：HW="-GHAS_DMA=1 -GHAS_PWM=1"

EX += snake
SNAKEDIR = $(or $(BUG),$(EXDIR)/snake)
# 每份程序的产物各有各的名字，几份同时跑也不会互相覆盖
SNAKE    = snake$(if $(BUG),_$(notdir $(BUG)),$(if $(SOL),_sol))
SNAKESIM = $(PY) sim/build.py -GRAM_BYTES=262144 -GHAS_VIDEO=1 $(HW)
SHOTS   ?= 10,90,115
comma := ,
# 要存的最后一帧：跑到那里就够了
LASTSHOT = $(lastword $(subst -, ,$(subst $(comma), ,$(SHOTS))))
.PHONY: ex-snake snake-elf snake-shots snake-bugs

snake-elf: | $(B)
	@$(MAKE) -s elf-$(SNAKE) APP="$(wildcard $(SNAKEDIR)/*.c)" DEFS="-Iex/snake" RAM=256K OPT=-O2

ex-snake: snake-elf
	@sim=`$(SNAKESIM)` && $(PY) accept_snake.py $$sim $(B)/$(SNAKE).elf $(PLUS)

snake-shots: snake-elf
	@rm -f $(B)/snake-*.png
	@sim=`$(SNAKESIM)` && $$sim --play ex/snake/keys.txt --shots $(SHOTS) --small --shot-name $(B)/snake --frames $(LASTSHOT) --max 400M $(B)/$(SNAKE).elf > $(B)/snake_shots.log; ls $(B)/snake-*.png

snake-bugs:
	@for d in bugs/snake/*/; do echo "── $$d"; $(MAKE) -s ex-snake BUG=$${d%/} | grep -E "错了|PASS|FAIL"; done; true
