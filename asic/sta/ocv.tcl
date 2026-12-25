# 片内差异（OCV）：走得慢的按慢 LATE 倍算，走得快的按快 EARLY 倍算。CRPR=1 把两条时钟路共用的那一段还回来
create_clock -name clk -period 1 [get_ports clk]
set_propagated_clock [get_clocks clk]                    ;# 时钟真的沿着缓冲器走，不再当成同时到达
set_timing_derate -late  $LATE
set_timing_derate -early $EARLY
set sta_crpr_enabled $CRPR
report_checks -path_delay max -to [get_cells ff_b] -format full_clock_expanded -digits 4
report_checks -path_delay min -to [get_cells ff_b] -format full_clock_expanded -digits 4
