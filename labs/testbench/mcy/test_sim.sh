#!/usr/bin/env bash
# MCY 给每个变异体开一个目录，在里面运行这个脚本：做出改坏的网表，用随机测试台跑一遍，把结论写进 output.txt
# 网表里参数已经定死（深度 4，位宽 8），所以例化时那一串参数要去掉
exec 2>&1
set -e
bash "$SCRIPTS/create_mutated.sh" -o mutated.sv
sed 's/fifo  *#(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut/fifo dut/' "$PRJDIR/tb_random.sv" > tb.sv
iverilog -g2012 -Ptb_random.DEPTH=4 -s tb_random -o sim.vvp mutated.sv "$PRJDIR/fifo_cov.sv" tb.sv
if vvp -n sim.vvp $(cat "$PRJDIR/plus.txt") > sim.out && grep -q "^PASS" sim.out; then
    echo "1 PASS" > output.txt
else
    echo "1 FAIL" > output.txt
fi
