* 五种去耦电容单元各有多大电容。每个单元就是一只 P 管加一只 N 管，栅极接到对面的电源上，管子一直开着：栅和沟道就是电容的两块极板
* 单独运行：ngspice -b decap.sp      尺寸抄自 PDK 的 sky130_fd_sc_hd.spice，单位微米
.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.temp 25

.subckt decap vdd l=1
xp vdd 0 vdd vdd sky130_fd_pr__pfet_01v8_hvt w=0.87 l={l}
xn 0 vdd 0 0     sky130_fd_pr__nfet_01v8     w=0.55 l={l}
.ends

* 每个单元接一个 1.8 V 的电源，叠加 1 伏的交流小信号，量流进去的交流电流
v3  p3  0 dc 1.8 ac 1
v4  p4  0 dc 1.8 ac 1
v6  p6  0 dc 1.8 ac 1
v8  p8  0 dc 1.8 ac 1
v12 p12 0 dc 1.8 ac 1
x3  p3  decap l=0.59
x4  p4  decap l=1.05
x6  p6  decap l=1.97
x8  p8  decap l=2.89
x12 p12 decap l=4.73

.control
ac lin 1 1meg 1meg
let k = 1/(2*pi*1meg)
let c3  = -imag(i(v3))*k
let c4  = -imag(i(v4))*k
let c6  = -imag(i(v6))*k
let c8  = -imag(i(v8))*k
let c12 = -imag(i(v12))*k
print c3 c4 c6 c8 c12
.endc
.end
