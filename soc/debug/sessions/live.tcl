# 不停机，隔一会儿看一眼变量 found。只用 OpenOCD，不开 GDB（GDB 一连上来，处理器就会停）
# board: forever
# symbols: found
# after: 0.5
# expect: running
init
riscv set_mem_access sysbus
for {set i 0} {$i < 5} {incr i} {
    sleep 300
    puts "found = [expr [soc.cpu read_memory $found 32 1 phys]]    [soc.cpu curstate]"
}
shutdown
