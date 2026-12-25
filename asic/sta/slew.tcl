# 把 u2 的输出接上 LOAD pF 的负载，看它自己和下一级各变成什么样；再看库里的上限有没有超
source three.sdc
set_load $LOAD [get_nets n2]
report_checks -path_delay max -through [get_pins u2/Y] -format full -fields {slew capacitance} -digits 3
puts "── 超过库里上限的地方 ──"
report_check_types -max_slew -max_capacitance -violators
