练习 measure：按 .lib 的定义量
* 延迟：输入过 50% 到输出过 50%。转换时间：20% 到 80%。1.8 V 的 50%、20%、80% 是 0.9、0.36、1.44 V。

.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.include "build/cells.spice"
.temp 25
vdd vdd 0 1.8
vin a 0 pulse(0 1.8 0.1n 88.55p 88.55p 0.9n 4n)
x1 0 vdd a vdd y 0 sky130_fd_sc_hd__inv_1
cl y 0 9.52f

.control
tran 0.5p 1.8n
meas tran tpd_fall trig v(a) val=0.9  rise=1 targ v(y) val=0.9  fall=1
meas tran tpd_rise trig v(a) val=0.9  fall=1 targ v(y) val=0.9  rise=1
meas tran tr_fall  trig v(y) val=1.44 fall=1 targ v(y) val=0.36 fall=1
meas tran tr_rise  trig v(y) val=0.36 rise=1 targ v(y) val=1.44 rise=1
.endc
.end
