# 拿一份改坏的电路跑一个测试台：bash sim.sh 测试台。结论写进 output.txt，“编号 PASS”或者“编号 FAIL”
exec > sim.log 2>&1
bash $SCRIPTS/create_mutated.sh -o mutated.v
if ! iverilog -g2012 -s tb -o sim.vvp mutated.v $PRJDIR/$1; then
    echo "1 ERROR" > output.txt             # 编译不过是脚本的错，不能算“抓住了”
elif vvp -n sim.vvp; then
    echo "1 PASS" > output.txt
elif grep -q "mode none" input.txt; then
    echo "1 ERROR" > output.txt             # 第 1 份原封没动，测试台却说错，那是测试台的错
else
    echo "1 FAIL" > output.txt
fi
