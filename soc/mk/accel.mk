# 自定义指令与矩阵加速器这一章的程序。部件的测试台、标准答案、训练脚本在 accel/ 里，那里有自己的 Makefile
#   make run-matmul             int8 的矩阵乘法，四种 C 写法
#   make run-dot4 LOCKSTEP=1    最里层换成自定义的点积指令；对照用的模拟器也认识它们
#   make run-mmaccel            同一个乘法交给矩阵加速器
#   make run-digits             认 100 个手写数字，四种办法
APPS   += matmul dot4
CHECKS += accel-programs
# 加速器直接改内存，模拟器里没有它，所以这两个程序不能逐条对照；答案对不对，程序自己会查
accel-programs: | $(B)
	@for a in mmaccel digits; do $(MAKE) -s run-$$a PLUS="--max 50M" > $(B)/check_$$a.log 2>&1 && echo "PASS  $$a" || { cat $(B)/check_$$a.log; echo "FAIL  $$a"; exit 1; }; done
.PHONY: accel-programs
