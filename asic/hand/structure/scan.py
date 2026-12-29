"""触发器里自带的二选一：一个 32 位寄存器，每个周期从两路里存一路。

    python3 scan.py          工具最好的几份，和每位只用一只 sdfxtp_1 的一份；功能都拿 RTL 证明过

sdfxtp_1 是给扫描链用的触发器：SCE 是 0 时存 D，是 1 时存 SCD。不做扫描链的话，它就是“二选一加触发器”，比分开的两个单元小。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import toolside as T  # noqa: E402

RTL = "asic/hand/structure/rtl/pick32.sv"


def by_hand() -> dict:
    n = C.Net("pick32", clk=("input", 1), s=("input", 1), a=("input", 32), b=("input", 32), q=("output", 32))
    line = [n.buf_8(n.s[0]) for _ in range(2)]                                  # s 要推 32 只脚，分给两只缓冲器
    for i in range(32):
        n.q[i] = n.sdfxtp_1(CLK=n.clk[0], D=n.b[i], SCD=n.a[i], SCE=line[i % 2])
    return n.module()


def main() -> int:
    rows = T.sweep("pick32", RTL, "pick32")
    small, fast = min(rows, key=lambda r: (r["area"], r["delay"])), min(rows, key=lambda r: r["delay"])
    m = by_hand()
    print("  面积 µm²   延迟 ps")
    for say, net in ((f"工具，{rows[0]['runs']} 次里最小的", small["net"]), ("工具，最快的", fast["net"]), ("每位一只 sdfxtp_1", m)):
        ok, why = J.prove(net, RTL, "pick32")
        if not ok:
            sys.exit(f"FAIL  {say}：{why}")
        print(f"  {C.area(net):>6.0f}   {J.timing(net):>6.0f}    {say}：" + "，".join(f"{k} {v}" for k, v in list(C.count(net).items())[:4]))
    print("PASS  三份都和 RTL 证明等价")
    return 0


if __name__ == "__main__":
    sys.exit(main())
