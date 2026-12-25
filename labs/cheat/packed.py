#!/usr/bin/env python3
"""一长串加法器，中间结果放在一个打包的二维向量里，还是放在数组里：Icarus 跑起来差多少。

    python3 -B packed.py            32 位的乘法器，32 级，各 300 组输入，比 vvp 用掉的 CPU 时间
"""
from __future__ import annotations

import resource
import sys

from sim import B, sh

N, VEC = 32, 300
FORM = {"打包的 logic [N:0][63:0] acc": "logic [N:0][63:0] acc;", "数组 logic [63:0] acc [N+1]": "logic [63:0] acc [N+1];"}


def cpu(cmd) -> tuple[float, str]:
    a = resource.getrusage(resource.RUSAGE_CHILDREN)
    rc, out = sh(cmd)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    assert rc == 0, out
    return b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime, out


def main() -> int:
    took, said = [], []
    for i, (name, decl) in enumerate(FORM.items()):
        f, exe = B / f"packed{i}.sv", B / f"packed{i}.vvp"
        f.write_text(f"""// {name}
module packed_tb;
    localparam int N = {N};
    logic [31:0] a, b;
    {decl}
    assign acc[0] = 64'd0;
    for (genvar i = 0; i < N; i++) begin : g_row                // 乘法：一行一行加起来
        assign acc[i+1] = acc[i] + (b[i] ? 64'(a) << i : 64'd0);
    end
    int bad = 0;
    initial begin
        repeat ({VEC}) begin
            a = $urandom;
            b = $urandom;
            #1 if (acc[N] !== 64'(a) * 64'(b)) bad++;
        end
        $display("错 %0d 次", bad);
    end
endmodule
""", encoding="utf-8")
        cpu(["iverilog", "-g2012", "-o", exe, f])
        t, out = cpu(["vvp", "-n", exe])
        took.append(t)
        said.append(out.strip())
        print(f"{name:<34} {t:7.2f} 秒    {out.strip()}")
    times = took[0] / max(took[1], 0.01)
    print(f"差 {times:.0f} 倍，结果一样")
    return 0 if said[0] == said[1] == "错 0 次" and times > 10 else 1


if __name__ == "__main__":
    sys.exit(main())
