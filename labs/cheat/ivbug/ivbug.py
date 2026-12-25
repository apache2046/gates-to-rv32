#!/usr/bin/env python3
"""同一个式子用七种写法各写一份，每种喂两万组随机输入，数一数 Icarus 算错几次。

    python3 -B ivbug/ivbug.py                 用课程自带的 Icarus（.tools/ 里的那份）
    python3 -B ivbug/ivbug.py --bin system    你自己装的那份（系统 PATH 上的）
    python3 -B ivbug/ivbug.py --bin 目录       换一份 Icarus：给出它的 bin 目录
    python3 -B ivbug/ivbug.py --doctor        改跑 tools/doctor.py 里的那道检查题
    python3 -B ivbug/ivbug.py --save 文件      把结果连同版本号追加进一份 JSON 记录
    python3 -B ivbug/ivbug.py --json          给生成网页的脚本用

每种写法都在输入稳定 5 ns 之后才核对。参考答案由测试台里的函数另算一遍，不经过被测的写法。
有一处算错就以非零状态退出。
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

N = 20000
# 名字: (模块里的写法, 参考答案)
FORMS: dict[str, tuple[str, str]] = {
    "always_comb，读一段：sum[31:0]": ("always_comb begin if (op) y = a ^ b; else y = sum[31:0]; end", "op ? a ^ b : a + b"),
    "always_comb，读一位：sum[3]": ("always_comb begin if (op) y = a ^ b; else y = {31'b0, sum[3]}; end", "op ? a ^ b : ((a + b) >> 3) & 32'd1"),
    "always_comb，case (sum[2:0])": ("always_comb begin y = a ^ b; case (sum[2:0]) 3'd0: y = 32'd1; 3'd5: y = 32'd2; default: ; endcase end",
                                    "(((a + b) & 7) == 0) ? 32'd1 : (((a + b) & 7) == 5) ? 32'd2 : a ^ b"),
    "always_comb，读结构体的一个字段": ("always_comb begin if (op) y = a ^ b; else y = {28'b0, s.val}; end", "op ? a ^ b : (a + b) & 32'd15"),
    "always_comb，只读整个信号": ("always_comb begin if (op) y = a ^ b; else y = low; end", "op ? a ^ b : a + b"),
    "always @*，读一段": ("always @* begin if (op) y = a ^ b; else y = sum[31:0]; end", "op ? a ^ b : a + b"),
    "assign，读一段": ("assign y = op ? a ^ b : sum[31:0];", "op ? a ^ b : a + b"),
}
TB = """`timescale 1ns/1ps
typedef struct packed { logic [2:0] kind; logic sel; logic [3:0] val; } s_t;

module leaf (input logic [31:0] a, input logic [31:0] b, input logic op, output logic [31:0] y);
    logic [32:0] sum;
    logic [31:0] low;
    s_t          s;
    assign sum = {1'b0, a} + {1'b0, b};
    assign low = sum[31:0];
    assign s   = sum[7:0];
    @FORM@
endmodule

module tb;
    // 操作数从小存储器和选择器里来：输入一起变时，sum 会在同一时刻里先变成别的值、再变回来
    logic [31:0] imm = 0, da, db, b, y, want, mem [4];
    logic        sel = 0, op = 0;
    logic [1:0]  ia = 0, ib = 0;
    int          bad = 0;
    assign da = mem[ia];
    assign db = mem[ib];
    assign b  = sel ? imm : db;
    leaf u (.a(da), .b(b), .op(op), .y(y));

    function automatic logic [31:0] answer(input logic [31:0] a, input logic [31:0] b, input logic op);
        answer = @REF@;
    endfunction

    initial begin
        for (int i = 0; i < 4; i++) mem[i] = 32'(i * 7 + 1);
        repeat (@N@) begin
            #5 {ia, ib, sel, op} = 6'($urandom);
            imm = $urandom_range(15);
            #5 want = answer(da, b, op);
            if (y !== want) bad++;
        end
        $display("bad=%0d", bad);
        $finish(0);
    end
endmodule
"""


def tool(name: str, bindir: str) -> str:
    return str(Path(bindir).expanduser() / name) if bindir else name


def version(bindir: str) -> str:
    out = subprocess.run([tool("iverilog", bindir), "-V"], env=tool_env(), capture_output=True, text=True).stdout
    m = re.search(r"Icarus Verilog version (.+)", out)
    return m.group(1).strip() if m else "?"


def run_one(src: str, bindir: str) -> tuple[int, str]:
    """返回（算错几次, 编译时说的第一句话）。编译或运行失败时次数是 -1。"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "t.sv").write_text(src, encoding="utf-8")
        c = subprocess.run([tool("iverilog", bindir), "-g2012", "-o", "t.vvp", "t.sv"], cwd=d, env=tool_env(), capture_output=True, text=True)
        said = (c.stdout + c.stderr).strip().split("\n")[0]
        if c.returncode:
            return -1, said
        r = subprocess.run([tool("vvp", bindir), "-n", "t.vvp"], cwd=d, env=tool_env(), capture_output=True, text=True)
    m = re.search(r"bad=(\d+)", r.stdout)
    return (int(m.group(1)) if m else -1), said


def width(s: str) -> int:
    return sum(2 if ord(c) > 0x2E7F else 1 for c in s)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bin", default="")
    ap.add_argument("--save", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--doctor", action="store_true")
    a = ap.parse_args()
    if a.bin == "system":
        mine = [p for p in os.environ.get("PATH", "").split(os.pathsep) if ".tools" not in p]       # 去掉课程自带的
        found = shutil.which("iverilog", path=os.pathsep.join(mine))
        if not found:
            print("系统 PATH 上没有 iverilog")
            return 2
        a.bin = str(Path(found).parent)
    if a.doctor:                                   # 自检脚本里的那道题，也应当抓得住出错的版本
        import doctor
        bad, _ = run_one(doctor.ALWAYS_COMB, a.bin)
        print(f"{version(a.bin)}\ntools/doctor.py 的检查题：2000 组里错 {bad} 组" + ("" if bad else "，正常"))
        return 1 if bad else 0
    rows = []
    for name, (form, ref) in FORMS.items():
        bad, said = run_one(TB.replace("@FORM@", form).replace("@REF@", ref).replace("@N@", str(N)), a.bin)
        rows.append({"form": name, "bad": bad, "said": said})
    rec = {"version": version(a.bin), "date": datetime.date.today().isoformat(), "n": N, "rows": rows}
    if a.save:
        p = Path(a.save)
        old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
        old = [r for r in old if r["version"] != rec["version"]] + [rec]
        p.write_text(json.dumps(old, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if a.json:
        print(json.dumps(rec, ensure_ascii=False))
    else:
        print(f"Icarus {rec['version']}：每种写法 {N} 组随机输入")
        for r in rows:
            print(f"  {r['form']}{' ' * max(1, 36 - width(r['form']))}错 {r['bad']:>5}")
        total = sum(r["bad"] for r in rows)
        print("PASS  七种写法全部算对" if total == 0 else "FAIL  有的写法算错了：这一版 Icarus 的仿真结果不可信")
    return 1 if any(r["bad"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
