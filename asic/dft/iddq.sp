* 一处短路，电源的静态电流会变成多少？两个首尾相接的反相器，中间那根线 m 和地线之间掉了一粒灰尘（电阻 Rbad）
* 运行：make iddq。要先在课程根目录装好晶体管模型：python3 tools/setup.py --spice
.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.temp 25
* 漏电只有皮安，解方程的误差要收得比它更小
.option gmin=1e-15 abstol=1e-16 reltol=1e-4

* 尺寸和工艺库里的 inv_1 相同（微米）
.subckt inv a y vdd
XN  y a 0   0    sky130_fd_pr__nfet_01v8      w=0.65 l=0.15 sa=0.2 sb=0.2
XP  y a vdd vdd  sky130_fd_pr__pfet_01v8_hvt  w=1    l=0.15 sa=0.2 sb=0.2
.ends

Vdd   vdd 0  1.8
Va    a   0  0
X1    a   m  vdd  inv
X2    m   y  vdd  inv
Rbad  m   0  1e15

.control
* 1e15 欧就是没有缺陷。每种电阻量两次：a = 1（m 本来就是 0）和 a = 0（m 应当是 1）
foreach r 1e15 1000 10000 100000
  alter Rbad = $r
  foreach va 1.8 0
    alter Va dc = $va
    op
    let i = -i(Vdd)
    let vm = v(m)
    let vy = v(y)
    echo "ROW $r $va $&i $&vm $&vy"
  end
end
.endc
.end
