* 两只双极晶体管，电流一样，大小差八倍：它们的电压随温度怎样变
* 运行：make vbe（就是 ngspice -b vbe.sp），曲线写进 build/vbe.txt
.include "../../.tools/pdk/sky130_spice/analog_tt.spice"

* 这里的 PNP 只当二极管用：集电极和基极接地，电流从发射极灌进去。m=8 是八只并联
I1   0 a  5u
XQ1  0 0 a  sky130_fd_pr__pnp_05v5_W3p40L3p40  m=1
I2   0 b  5u
XQ2  0 0 b  sky130_fd_pr__pnp_05v5_W3p40L3p40  m=8

.control
* 温度从 -40 扫到 125 度，每 5 度一步
dc temp -40 125 5
let v1 = v(a)
let dv = v(a) - v(b)
wrdata build/vbe.txt v1 dv
echo "── 一只管子的电压"
meas dc v1_m40 find v1 at=-40
meas dc v1_25  find v1 at=25
meas dc v1_125 find v1 at=125
echo "── 两只管子的电压差，和 kT/q × ln 8"
meas dc dv_m40 find dv at=-40
meas dc dv_25  find dv at=25
meas dc dv_125 find dv at=125
let theory_25 = 8.617333e-5 * 298.15 * ln(8)
print theory_25
echo "── 斜率：每度变多少伏。最后一行是让两个斜率正好抵消的倍数"
let slope_v1 = (v1_125 - v1_m40) / 165
let slope_dv = (dv_125 - dv_m40) / 165
let ratio = -slope_v1 / slope_dv
print slope_v1 slope_dv ratio
.endc
.end
