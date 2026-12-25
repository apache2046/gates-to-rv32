* 一只 N 管和一只 P 管：电流随栅极、漏极的电压怎样变
* 运行：make fets（就是 ngspice -b fets.sp），曲线写进 build/
.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.temp 25
.option gmin=1e-15

* 元件的写法：名字  节点…  型号  尺寸（微米）。管子的四个节点依次是漏极、栅极、源极、衬底
Vg   g  0  1.8
Vd   d  0  1.8
XN   d  g  0  0  sky130_fd_pr__nfet_01v8       w=0.65 l=0.15 sa=0.2 sb=0.2

* P 管的源极和衬底接电源，栅极、漏极比电源低多少，由 Eg、Ed 跟着 g、d 走，这样两只管子能一起扫
Vdd  vdd  0  1.8
Eg   gp vdd  g 0  -1
Ed   dp vdd  d 0  -1
XP   dp gp vdd vdd  sky130_fd_pr__pfet_01v8_hvt  w=1 l=0.15 sa=0.2 sb=0.2

.control
* ① 栅压固定在 0.6、0.9 … 1.8 V，漏压从 0 扫到 1.8 V
dc Vd 0 1.8 0.02 Vg 0.6 1.8 0.3
let i_n = -i(Vd)
let i_p = i(Ed)
wrdata build/fets_drain.txt i_n i_p
* ② 漏压固定在 1.8 V，栅压从 0 扫到 1.8 V
dc Vg 0 1.8 0.01
let i_n = -i(Vd)
let i_p = i(Ed)
wrdata build/fets_gate.txt i_n i_p
echo "── 导通时的电流（栅压 1.8 V）"
meas dc on_n find i_n at=1.8
meas dc on_p find i_p at=1.8
echo "── 关断时的电流（栅压 0 V）"
meas dc off_n find i_n at=0
meas dc off_p find i_p at=0
echo "── 阈值电压：电流达到 100 nA x 宽 / 长 时的栅压"
meas dc vt_n when i_n=0.4333u
meas dc vt_p when i_p=0.6667u
echo "── 低于阈值之后，栅压再降多少，N 管的电流才小十倍"
meas dc v_10n when i_n=10n
meas dc v_1n  when i_n=1n
let step_n = v_10n - v_1n
print step_n
.endc
.end
