* 两根并排的线：上面一根（a，干扰的）和下面一根（v，被干扰的）。每根线由一个反相器驱动，末端接一个反相器
* 单独运行：ngspice -b xtalk.sp      改下面的 .param 就是换一种布法；xtalk.py 也是改这几行再运行
.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.temp 25

.param len=500          ; 线长，微米
.param r=0.893          ; 每微米电阻：第 2 层 0.125 欧每方，线宽 0.14 微米
.param cc=0.0732f       ; 每微米，两根线之间（占相邻的两条轨道）
.param cg=0.0898f       ; 每微米，对其余的一切（全部连线的平均）
.param ka=8  kv=2       ; 两个驱动反相器的大小，1 就是 inv_1
.param a0=0  a1=1.8     ; a 的输入从多少伏变到多少伏（输出相反）
.param v0=1.8  v1=0     ; v 的输入；两个数一样，这根线就一直不动
.param skew=0           ; a 比 v 晚多少动，负数是早

.subckt inv a y vdd size=1
xp y a vdd vdd sky130_fd_pr__pfet_01v8_hvt w=1    l=0.15 m={size}
+  ad=0.26  as=0.26  pd=2.52 ps=2.52
xn y a 0   0   sky130_fd_pr__nfet_01v8     w=0.65 l=0.15 m={size}
+  ad=0.169 as=0.169 pd=1.82 ps=1.82
.ends

* 一小段：两根线各有电阻、对地电容，中间夹着耦合电容。整根线切成 10 段
.subckt seg a b c d
ra a b {r*len/10}
rv c d {r*len/10}
ca b 0 {cg*len/10}
cv d 0 {cg*len/10}
cm b d {cc*len/10}
.ends

vdd vdd 0 1.8
va  ai 0 pwl(0 {a0} {2n+skew} {a0} {2.06n+skew} {a1})
vv  vi 0 pwl(0 {v0} 2n {v0} 2.06n {v1})
xda ai a0 vdd inv size={ka}
xdv vi v0 vdd inv size={kv}
x1 a0 a1 v0 v1 seg
x2 a1 a2 v1 v2 seg
x3 a2 a3 v2 v3 seg
x4 a3 a4 v3 v4 seg
x5 a4 a5 v4 v5 seg
x6 a5 a6 v5 v6 seg
x7 a6 a7 v6 v7 seg
x8 a7 a8 v7 v8 seg
x9 a8 a9 v8 v9 seg
x10 a9 a10 v9 v10 seg
xra a10 ao vdd inv size=1
xrv v10 vo vdd inv size=1

.control
tran 1p 6n
wrdata build/xtalk.txt v(ai) v(a10) v(vi) v(v10) v(vo)
meas tran vmax max v(v10)
meas tran vmin min v(v10)
.endc
.end
