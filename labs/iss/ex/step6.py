"""第 6 步：运行官方的指令测试。检查：make ex-step6"""
from step5 import *


def run_test(words):
    """运行一个官方测试，words 是它的机器码。返回一个数：
       0    通过了：停机时 gp（x3）是 1，a0（x10）是 0
       n    第 n 小项不对：停机时 gp = 2 × n + 1
       -1   没有结论：执行了十万条还没有停机，或者停下来时 gp 是别的值
    程序中途出错时，run() 会抛出 SimError，让它抛出去就行。
    """
    todo("run_test")
