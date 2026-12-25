// 二选一拆成四段组合逻辑。最后一行把 y 的每次变化都打印出来
`timescale 1ns/1ns
module tb_mux;
    logic a = 1'b1, b = 1'b1, s = 1'b1;
    logic ns, p, q, y;

    always_comb q  = b & s;
    always_comb ns = ~s;
    always_comb y  = p | q;
    always_comb p  = a & ns;

    initial begin
        $dumpfile("build/mux.vcd");
        $dumpvars(0, tb_mux);
        if ($test$plusargs("low")) {a, b} = 2'b00;    // 平时不会执行；没有这一行，Verilator 会把 y 当成常数 1
        #10 s = 1'b0;
        #10 $finish(0);
    end

    always @(y) $display("%0d ns  y 变成 %b", $time, y);
endmodule
