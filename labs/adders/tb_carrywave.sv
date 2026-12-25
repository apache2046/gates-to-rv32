`timescale 1ns/1ps
// 看进位怎样一位一位地走：8 位行波进位，每个全加器延迟 1 ns
module tb_carrywave;
    logic [7:0] a, b, sum;
    logic       cin, cout;
    logic       c1, c2, c3, c4, c5, c6, c7, c8;     // 进入第 1 到 7 位的进位，c8 就是 cout

    ripple #(.N(8)) dut (.*);
    assign {c8, c7, c6, c5, c4, c3, c2, c1} = dut.c[8:1];

    initial begin
        $dumpfile("build/carrywave.vcd");
        $dumpvars(0, tb_carrywave);
        a = 8'h00; b = 8'h00; cin = 1'b0;
        #20 a = 8'hff; b = 8'h01;                   // 最坏情况：进位从第 0 位走到头
        #20 a = 8'h00; b = 8'h00;
        #20 a = 8'h5a; b = 8'h33;                   // 随便两个数
        #20 $finish;
    end

    initial begin
        #21.5;                                      // 第一级全加器在 21 ns 算完，等半纳秒再看
        for (int i = 1; i <= 8; i++) begin
            $display("  过了 %0d ns  sum=%b cout=%b", i, sum, cout);
            #1;
        end
    end
endmodule
