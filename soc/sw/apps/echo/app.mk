# 没有人坐在键盘前面也能检查：照剧本来（KEYS= 换成真的键盘）
KEYS ?= sw/apps/echo/keys.txt
PLUS_echo = $(if $(KEYS),--script $(KEYS))
ISSOPT_echo = $(if $(KEYS),--script $(KEYS))
