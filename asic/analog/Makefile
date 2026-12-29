# 数字芯片里的模拟零件：ngspice + sky130 的晶体管、双极晶体管、电阻、电容。先在课程根目录运行 python3 tools/setup.py --spice（装过旧版的也要再运行一次）
#
# 带隙基准（bandgap.spice）：
#   make vbe                  两只 PNP 的电压随温度怎样变，手写的网表 vbe.sp
#   make bandgap              ref 随温度变多少；make bandgap-r2 换五个 R2；make bandgap-line 换电源电压；make bandgap-mc 24 颗芯片
#   make bandgap-states       电流是多少的时候两边一样高
#   make bandgap-start        三种上电速度，起不起得来；加 DUT=bugs/bandgap_nostart.spice 或 DUT=bugs/bandgap_swapped.spice 换成坏的
#   make bandgap-wait         没有启动电路，一直等下去
#   make bandgap-ghost        换一种电阻，求解器会报出不可能的解
# 低压差稳压器（ldo.spice）：
#   make ldo                  负载、输入慢慢变；低压差
#   make ldo-step             负载突然变，换四种输出电容
#   make ldo-loop             绕反馈环一圈：放大几倍，相位裕度
#   make ldo-ripple           输入的波纹漏到输出多少
# 复位（por_rc.spice 是教科书上的，por.spice 是修好的）：
#   make wake                 64 个记一位的环，通电以后各停在哪里
#   make por-rc    make por   五种上电速度
#   make por-dip              电源中途掉下去；加 DUT=por_rc.spice 看教科书上的那种
#   make por-temp             冷和热的时候在多少伏撤销复位，又等多久
#   make res-temp             两种电阻冷热差多少：厂家的文件原样、改过的、按公式手算，三样对照
# 振荡器和锁相环（vco.spice、xtal.spice、pll.py）：
#   make vco                  控制电压和频率；make vco-corners 换工艺角、温度、电源；make vco-save 重新写 vco_curve.csv
#   make step                 时间步长把频率量错多少
#   make xtal                 石英振荡器起振；make xtal-corners 起振以后的频率
#   make pll                  三种滤波器；加 R=4700 C1=150 C2=10 自己试一组（欧、pF）
#   make pll-early            停得太早的测试；make pll-jitter 随机误差；make pll-spice 和 ngspice 对照
# 电平转换和静电（shifter.spice、esd.spice）：
#   make shift-direct         1.8 V 直接去推 3.3 V 的反相器；make shift 对的做法
#   make shift-low            核心电压 1.2 V，加 WN=20 WP=0.6 LP=0.5 换尺寸
#   make esd                  人体模型打在引脚上，加 HV=4000 换电压；make esd-power 正常上电时钳位管动不动
# 合起来：
#   make powerup              从 0 V 到撤销复位；加 NOSTART=1 基准没有启动电路，加 RC=1 用教科书上的复位
# 其他：
#   make plot-NAME            画成网页 build/plot_NAME.html：vbe r2 states start step por vco xtal pll shift esd powerup
#   make widgets              网页上的两个部件和 Python、ngspice 对一遍，要有 Node.js
#   make ex-NAME              检查练习：ratio start por filter down；加 SOL=1 检查参考答案
#   make check                抽查上面各项，并确认几份故意弄坏的会被发现；全部参考答案都要通过
OWN_CHECK := 1
EX := ratio start por filter down
include ../../labs/common.mk
export PATH := $(PATH):/opt/homebrew/bin:/usr/local/bin
export DUT R C1 C2 WN WP LP HV

# ngspice 的开场白，终端上不看；全文在 build/*.log
NOISE  := ^$$|^Note:|^Circuit:|^option SCALE|^Doing analysis|^Using KLU|^No\. of Data

.PHONY: vbe bandgap bandgap-r2 bandgap-line bandgap-mc bandgap-states bandgap-start bandgap-wait bandgap-ghost ldo ldo-step ldo-loop ldo-ripple wake por por-rc por-dip por-temp \
	vco vco-corners vco-save step xtal xtal-corners pll pll-early pll-jitter pll-spice shift shift-direct shift-low esd esd-power powerup widgets res-temp

vbe: | $(B)
	@$(PY) -c "import anlib; anlib.need_models()"
	@$(if $(quiet),,echo "ngspice -b vbe.sp")
	@ngspice -b vbe.sp > $(B)/vbe.log 2>&1 || (cat $(B)/vbe.log; false)
	@grep -vE '$(NOISE)' $(B)/vbe.log

bandgap:
	@$(PY) bandgap.py temp
bandgap-r2 bandgap-line bandgap-mc bandgap-states bandgap-start bandgap-wait bandgap-ghost:
	@$(PY) bandgap.py $(@:bandgap-%=%)

ldo:
	@$(PY) ldo.py static
ldo-step ldo-loop ldo-ripple:
	@$(PY) ldo.py $(@:ldo-%=%)

wake:
	@$(PY) wake.py
por:
	@$(PY) por.py ramp
por-rc:
	@DUT=por_rc.spice $(PY) por.py ramp
por-dip por-temp:
	@$(PY) por.py $(@:por-%=%)
res-temp:
	@$(PY) restemp.py

vco:
	@$(PY) osc.py vco
vco-save:
	@$(PY) osc.py vco --save
vco-corners:
	@$(PY) osc.py corners
step:
	@$(PY) osc.py step
xtal:
	@$(PY) osc.py start
xtal-corners:
	@$(PY) osc.py xtal

pll:
	@$(PY) pll.py
pll-early pll-jitter pll-spice:
	@$(PY) pll.py $(@:pll-%=%)

shift:
	@$(PY) shift.py cross
shift-direct shift-low:
	@$(PY) shift.py $(@:shift-%=%)

esd:
	@$(PY) esd.py pulse
esd-power:
	@$(PY) esd.py power

powerup:
	@$(if $(NOSTART),BANDGAP=bugs/bandgap_nostart.spice) $(if $(RC),RESET=por_rc) $(PY) powerup.py

widgets:
	@$(PY) widget_check.py

plot-%:
	@$(PY) analog_plots.py $*

$(addprefix ex-,$(EX)): ex-%:
	@$(PY) judge.py $* $(EXDIR)

check:
	@$(PY) check.py
	@$(PY) widget_check.py
	@$(MAKE) -s solutions
	@echo "CHECK PASS：analog"
