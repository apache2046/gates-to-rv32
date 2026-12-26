* 从电路板到裸片：电路板的电源是理想的 1.8 V，经过封装的引线（电感和电阻）、裸片上的供电网格（电阻），接到片上的电容和一直在变的负载
* 单独运行：先 make droop 一次（它写出 build/load.inc，里面是处理器实测的电流波形），再 ngspice -b droop.sp
.param lw=2.65n         ; 一根引线的电感：48 脚 QFN 的键合线加引线框架，出处见“封装”一章
.param rw=0.294         ; 一根引线的电阻
.param pins=2           ; 电源有几根，地也有几根
.param rgrid=2.04       ; 供电网格（电源加地）从入口到一个平均位置的单元，由 grid.py 算出
.param cdie=282.5p      ; 片上的电容
.param vnom=1.8

vb board 0 {vnom}
lp board a   {2*lw/pins}
rp a     die {2*rw/pins + rgrid}
cd die   0   {cdie}
.include "build/load.inc"

.control
tran 20p 400n 0 20p
wrdata build/droop.txt v(die) i(lp)
.endc
.end
