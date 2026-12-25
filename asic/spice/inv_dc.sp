* 反相器的电压传输曲线：输入从 0 慢慢升到 1.8 V，每一步都等电路稳定下来再量
* 运行：make inv_dc（ngspice -b inv_dc.sp）
.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.include "build/cells.spice"
.temp 25

Vdd  vdd  0  1.8
Vin  a    0  0
* 工艺库里的 inv_1。六个引脚的次序和它的子电路一致：VNB VPB A VPWR Y VGND
X1   0 vdd a vdd y 0  sky130_fd_sc_hd__inv_1

.control
dc Vin 0 1.8 0.005
let i_supply = -i(Vdd)
let gain = deriv(v(y))
wrdata build/inv_dc.txt v(y) i_supply gain
echo "── 翻转点：输出等于输入的那一点"
meas dc vm when v(y)=v(a)
echo "── 斜率等于 -1 的两点：输入低于 vil 算 0，高于 vih 算 1"
meas dc vil when gain=-1 fall=1
meas dc voh find v(y) when gain=-1 fall=1
meas dc vih when gain=-1 rise=1
meas dc vol find v(y) when gain=-1 rise=1
echo "── 最陡处的放大倍数，和翻转时从电源直通到地的最大电流"
meas dc gmin min gain
meas dc i_max max i_supply
let nm_low = vil - vol
let nm_high = voh - vih
print nm_low nm_high
.endc
.end
