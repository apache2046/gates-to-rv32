// mystery 的测试台。应当的输出直接写成两串常数，免得泄露答案：第 i 位对应 {p, q, r} = i
`timescale 1ns/1ps
module tb_mystery;
    logic       p, q, r, f, g;
    logic [7:0] want_f = 8'b0011_1100;
    logic [7:0] want_g = 8'b1001_1100;
    int         bad = 0;

    mystery dut (.p(p), .q(q), .r(r), .f(f), .g(g));

    initial begin
        for (int i = 0; i < 8; i++) begin
            {p, q, r} = i[2:0];
            #10;
            if (f !== want_f[i] || g !== want_g[i]) begin
                $display("  p=%b q=%b r=%b：f=%b g=%b，应当是 f=%b g=%b", p, q, r, f, g, want_f[i], want_g[i]);
                bad++;
            end
        end
        if (bad != 0) begin
            $display("FAIL  mystery：8 种输入里有 %0d 种不对", bad);
            $fatal(1);
        end
        $display("PASS  mystery：8 种输入全部正确");
        $finish;
    end
endmodule
