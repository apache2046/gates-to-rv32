"""练习 rule：检查单上少了一条，把它补上。

flash（U2）和 PSRAM（U3）共用一组线。两片的引脚次序相同：1 片选，6 时钟，5、2、3、7 是四根数据线。
规矩：时钟和四根数据线，两片要接在同样的网络上；片选必须是两根不同的线；一只都不能空着。板上没有 U3 的时候，不用查。
"""


def check(b):
    """b 是一块板（net.py 里的 Board）。每发现一处不满足，就 yield 一句话；没有问题，就什么也不交出来。

    b.net("U2.6") 是 U2 的 6 号脚接着的网络名，空着的脚是空字符串；"U3" in b.parts 问板上有没有 U3。
    """
    if "U3" not in b.parts:
        return
    for pin, name in (("6", "时钟"), ("5", "IO0"), ("2", "IO1"), ("3", "IO2"), ("7", "IO3")):
        flash, psram = b.net(f"U2.{pin}"), b.net(f"U3.{pin}")
        if not flash or not psram:
            yield f"{name}（{pin} 号脚）空着"
        elif flash != psram:
            yield f"{name}：U2 接 {flash}，U3 接 {psram}"
    if not b.net("U2.1") or not b.net("U3.1"):
        yield "片选空着"
    elif b.net("U2.1") == b.net("U3.1"):
        yield "两片的片选是同一根线，会一起说话"
