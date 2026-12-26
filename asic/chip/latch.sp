* 藏在每个反相器里的晶闸管：取 20 µm 宽的一条，P 管的源极在 N 阱里，N 管的源极在旁边的 P 阱里
.param vio=3.3 dist=20 inj=1m long=100n
.param wide=20 um2='wide*0.5'

* 电源；阱和衬底各自经过抽头接到电源和地，抽头离源极 dist 微米
Vio    iovdd 0     {vio}
Rwell  iovdd well  {950*dist/wide}
Rsub   sub   0     {3000*dist/wide}

* 竖着的 PNP：P+ 源极 / N 阱 / 衬底。横着的 NPN：N+ 源极 / 衬底 / N 阱
Qp     sc    well  iovdd  pnp1 m={um2}
Qn     wc    sub   0      npn1 m={um2}
Rw1    well  wc    {950*1/wide}
Rs1    sub   sc    {3000*1/wide}
Cj     wc    sc    0.2p

* 焊盘接着另一只 P 管的漏极，在同一口阱里。外面从 100 ns 起往里灌 inj，灌 long 那么久
Qpad   sc    well  pad    pnp1 m={um2}
Iinj   0     pad   pulse(0 {inj} 100n 1n 1n {long})

.model pnp1 pnp(is=1.66e-19 bf=1.1 br=0.1 tf=0.5n)
.model npn1 npn(is=4.56e-18 bf=5   br=0.1 tf=0.5n)

* 这个电路有两个稳定的状态。从没有锁住的那一个开始
.nodeset v(well)={vio} v(wc)={vio} v(sub)=0 v(sc)=0
* ngspice 默认的梯形积分法在电流突然断掉以后会来回跳正负号，换成 gear 就不会
.options method=gear
.tran 0.2n 600n
.control
run
let ma = -1000*i(Vio)
let vw = v(iovdd)-v(well)
meas tran before find ma at=90n
meas tran during find ma at=195n
meas tran after  find ma at=590n
meas tran vsub   max v(sub) from=100n to=200n
meas tran vwell  max vw from=100n to=200n
set wr_singlescale
wrdata build/latch/latch.txt ma v(sub) vw v(pad)
.endc
.end
