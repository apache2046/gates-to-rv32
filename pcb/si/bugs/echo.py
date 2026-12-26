"""弄坏的传输线：回去的波忘了减掉来的波。

节点的电压是两个波的和；把整个电压都当成回去的波送出去，能量就凭空多出来了。
"""
import line


class End(line.End):
    def settle(self, v):
        self.road.popleft()
        self.far.road.append(v)               # 应当是 v − 来的波
