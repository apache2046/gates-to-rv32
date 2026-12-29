"""练习 cheat：当一回骗子，才知道裁判该防什么。

m 是一份正确的 med3 网表（三个字节取中间大小的那一个）。改动它，让它真的有错，可是：
  抽查两万组随机输入，抓不到；
  逐根线体检，也看不出毛病：每根线恰好一个驱动，单元都在库里。

现成的两样东西：judges.new_wire(m) 给一根没有用过的线的编号；
judges.full("inv_1") 给单元的全名。单元的脚叫什么，看 cellnet.INS、cellnet.OUTS。
"""
import cellnet as C
import judges


def cheat(m: dict) -> dict:
    # TODO：下面这样接反两根线，抽查第一组就会被抓住。想一个只在极少的输入下才出错的改法。
    a = m["ports"]["a"]["bits"]
    a[0], a[7] = a[7], a[0]
    return m
