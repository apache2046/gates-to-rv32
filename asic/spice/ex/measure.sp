练习 measure：量法不对，数就对不上
* 电路没有错，错在最下面的四条 meas。电源 1.8 V，要量四个数：
*     tpd_fall   输入上升 → 输出下降的延迟
*     tpd_rise   输入下降 → 输出上升的延迟
*     tr_fall    输出下降的转换时间
*     tr_rise    输出上升的转换时间
* 门槛要和 .lib 写的一样（make thresholds）。现在的写法是照着另一本书抄来的。

.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.include "build/cells.spice"
.temp 25
vdd vdd 0 1.8
vin a 0 pulse(0 1.8 0.1n 88.55p 88.55p 0.9n 4n)
x1 0 vdd a vdd y 0 sky130_fd_sc_hd__inv_1
cl y 0 9.52f

.control
tran 0.5p 1.8n
meas tran tpd_fall trig v(a) val=0.18 rise=1 targ v(y) val=0.18 fall=1
meas tran tpd_rise trig v(a) val=1.62 fall=1 targ v(y) val=1.62 rise=1
meas tran tr_fall  trig v(y) val=1.62 fall=1 targ v(y) val=0.18 fall=1
meas tran tr_rise  trig v(y) val=0.18 rise=1 targ v(y) val=1.62 rise=1
.endc
.end
