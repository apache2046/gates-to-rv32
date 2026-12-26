# 半导体器件：自己写的一维仿真器（只用 Python 标准库），和教科书公式、ngspice、公开的测量数据对答案。
#
# 仿真器：solver.py（解方程的工具） silicon.py（材料） diode.py（PN 结） mos.py（MOS 电容和长沟道晶体管）；textbook.py 是对答案用的公式
#
#   make carriers             掺杂、温度和电阻率；从工艺文件里的电阻倒推掺杂
#   make balance              漂移和扩散怎样互相抵消
#   make pn                   PN 结的电荷、电场、宽度，和三角形公式比（NA= ND= 换掺杂）
#   make iv                   二极管的电流，和理想公式比（LIFE=1e-9 让载流子会复合）
#   make realdiode            真的二极管，四个温度（IHP 公开的测量数据）
#   make moscap               MOS 电容：堆积、耗尽、反型（TOX= 纳米，NA=；REAL=1 和真的电容比）
#   make mosfet               预测一只长沟道晶体管，和 ngspice 比（REAL=1 和真的管子比）
#   make short                沟道从 20 um 缩到 0.15 um（REAL=1 十只真的管子）
#   make speed                给电子限速：短沟道的电流，和漏极那头还剩多少电子
#   make barrier              沿着沟道的那道坝：漏极怎样把它拉低，阈值为什么会升高
#   make temp                 -40 到 125 摄氏度：漏电，还有越热越快的 P 管（REAL=1 真的管子）
# 故意弄坏：
#   make iv BUG=flux_plain    通量按“看上去天经地义”的写法；make pn BUG=mesh_even 网格一样宽；BUG=half_cells
# 看曲线：
#   make plot-iv              画成网页 build/plot_iv.html。可以画的：carriers pn iv bernoulli moscap mosfet short speed barrier temp
# 其他：
#   make curves               抽几条 ngspice 曲线重新跑，和存好的比
#   make ex-NAME              检查练习 ex/NAME.*；加 SOL=1 检查参考答案
#   make check                抽查全部结论，确认弄坏的零件会被发现，参考答案都通过
# mosfet、short、speed、barrier、temp 用到 ngspice 和 SKY130 的晶体管模型（python3 tools/setup.py --spice）；没有装就用 data/ 里存好的曲线。
OWN_CHECK := 1
EX := ledger thermo flux cv channel
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin

EXPERIMENTS := carriers balance pn iv realdiode moscap mosfet short speed barrier temp
OPTS = $(if $(NA),--na $(NA)) $(if $(ND),--nd $(ND)) $(if $(TOX),--tox $(TOX)) $(if $(LIFE),--life $(LIFE)) $(if $(BUG),--bug $(BUG)) $(if $(REAL),--real)

.PHONY: $(EXPERIMENTS) curves widgets
$(EXPERIMENTS):
	@$(PY) $@.py $(OPTS)

plot-%:
	@$(PY) device_plots.py $* $(OPTS)

curves:
	@$(PY) ng.py --test

# 网页上三个部件里的 JavaScript 是同一个仿真器，这里拿随机的参数和 Python 对一遍；没有 node 就跳过
widgets:
	@$(PY) widget_check.py

$(addprefix ex-,$(EX)): ex-%: | $(B)
	@$(PY) judge.py $* $(EXDIR)

check: | $(B)
	@$(PY) check.py
	@$(PY) ng.py --test
	@$(PY) widget_check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：device"
