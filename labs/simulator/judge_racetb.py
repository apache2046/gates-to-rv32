"""练习 racetb 的裁判：正确的计数器在两个仿真器里都要放行，写错的两份都要抓住；再换上一份会盯着输入的计数器，看还有没有人抢沿。

    python3 -B judge_racetb.py ex/racetb.sv
"""
import sys

from lab import icarus, pad, run, verilator

# 功能和 counter.sv 一样，另外盯着 rst、en：上升沿到来的那个时刻，NBA 区之前（active 和 #0 都算）它们变了，就是在抢沿。
# 用 <= 改输入，写入在 NBA 区，这里看不见，所以不会被冤枉
WATCH = "build/counter_watch.sv"
with open("counter.sv", encoding="utf-8") as f:
    good = f.read()
with open(WATCH, "w", encoding="utf-8") as f:
    f.write("`timescale 1ns/1ps\n" + good.replace("endmodule", """
    realtime moved = -1.0;
    always @(rst or en) moved = $realtime;
    always @(posedge clk) begin
        #0; #0;
        if (moved == $realtime) begin
            $display("FAIL  counter：%0t，rst 或 en 就在上升沿的那一刻变了，还有一处在抢沿", $realtime);
            $fatal(1);
        end
    end
endmodule"""))

TB = sys.argv[1]
CASES = [("counter.sv", True, "Icarus"), ("counter.sv", True, "Verilator"),
         ("bugs/counter_noen.sv", False, "Icarus"), ("bugs/counter_wrap.sv", False, "Icarus"), (WATCH, True, "Icarus")]
bad = 0
for design, good, tool in CASES:
    if tool == "Icarus":
        sim = icarus("tb_counter", [design, TB], "build/racetb.vvp")
    else:
        sim = verilator("tb_counter", [design, TB], "build/v_racetb")
    code, out = run(sim, timeout=20)
    passed = code == 0 and "PASS" in out and "FAIL" not in out
    ok = passed == good
    bad += not ok
    print(f"  {'✓' if ok else '✗'} {pad(design, 22)} {pad(tool, 10)} 测试台{'放行' if passed else '报错'}" + ("" if ok else f"，应当{'放行' if good else '报错'}"))
    if not ok and not passed:
        print("      " + next((t for t in out.split("\n") if "FAIL" in t), "（没有打印 PASS）"))
if bad:
    print(f"FAIL  racetb：{bad} 处不对")
    sys.exit(1)
print("PASS  racetb：两个仿真器意见一致，写错的都抓住了，也没有人再抢沿")
