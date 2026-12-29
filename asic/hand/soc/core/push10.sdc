# 摆放、修时序时把周期说短 10%：估的线总比真的短，先留出余量。签核用的还是 core.sdc
set real_period $::env(CLOCK_PERIOD)
set ::env(CLOCK_PERIOD) [expr 0.9 * $real_period]
source [file join [file dirname [info script]] core.sdc]
set ::env(CLOCK_PERIOD) $real_period
