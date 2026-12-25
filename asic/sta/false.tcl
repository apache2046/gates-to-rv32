# 告诉工具：b 升上去、u2 跟着升、最后让 d 也升，这条路不存在
source three.sdc
proc worst {what} {
    set p [lindex [find_timing_paths -path_delay max -to [get_cells ff_y]] 0]
    set at [get_property [lindex [get_property $p points] end] arrival]
    puts [format "%s   到达 %.4f ns   slack %.4f ns" $what $at [get_property $p slack]]
}
worst "什么都不说     "
set_false_path -rise_from [get_cells ff_b] -rise_through [get_pins u2/Y] -rise_to [get_cells ff_y]
worst "加上 false path"
