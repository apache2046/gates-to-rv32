# 布局布线用的约束：和 soc.sdc 只差存储器时钟的相位，两个沿都晚 1 ns。为什么不一样，见 soc.sdc 里的说明。
set ::mem_up   0.575
set ::mem_down 0.675
source $::env(DESIGN_DIR)/soc.sdc
