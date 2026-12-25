* 量反相器的延迟：输入给一个来回，输出接一个电容，量四个时间
* 运行：make inv_tran（ngspice -b inv_tran.sp）
.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.include "build/cells.spice"
.temp 25

* 输入的转换时间 53.1 ps 是按 20% – 80% 算的，斜坡从 0 走到 100% 要长 1 / 0.6 倍：88.55 ps
.param slew=53.1329p  load=9.52062f  ramp={slew/0.6}

Vdd  vdd  0  1.8
*         低 高  何时开始 上升时间 下降时间 高电平多久 周期
Vin  a    0  pulse(0 1.8  0.1n  {ramp}  {ramp}  0.9n  4n)
X1   0 vdd a vdd y 0  sky130_fd_sc_hd__inv_1
CL   y    0  {load}

.control
* 每 0.2 ps 记一个点，算到 2 ns
tran 0.2p 2n
wrdata build/inv_tran.txt v(a) v(y)
echo "── 延迟：输入过 50%（0.9 V）到输出过 50%"
meas tran t_fall     trig v(a) val=0.9  rise=1   targ v(y) val=0.9  fall=1
meas tran t_rise     trig v(a) val=0.9  fall=1   targ v(y) val=0.9  rise=1
echo "── 转换时间：输出从 80%（1.44 V）到 20%（0.36 V），或者反过来"
meas tran slew_fall  trig v(y) val=1.44 fall=1   targ v(y) val=0.36 fall=1
meas tran slew_rise  trig v(y) val=0.36 rise=1   targ v(y) val=1.44 rise=1
.endc
.end
