# three.v 的约束只有一句：时钟 2 ns 一个周期。然后要最慢的那条路的完整报告
source three.sdc
report_checks -path_delay max -format full -fields {slew capacitance} -digits 4
