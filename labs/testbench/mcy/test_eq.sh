#!/usr/bin/env bash
# 改坏的和原来的有没有要紧的不同：带一个 mutsel 输入的网表，0 是原来的，1 是改坏的，交给求解器比
exec 2>&1
set -e
bash "$SCRIPTS/create_mutated.sh" -c -o mutated.il
cp "$PRJDIR/miter.sv" "$PRJDIR/miter.sby" .
if sby -f miter.sby > sby.out; then
    echo "1 PASS" > output.txt
else
    echo "1 FAIL" > output.txt
fi
