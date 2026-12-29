// 量功耗用：给布完线的乘法器喂随机数，每 10 ns 一对，带着布线以后的延迟，记下每根线的翻转。
// 毛刺也算翻转：部分积到达的先后不同，全加器会多翻几次，这部分能量是真的。
`timescale 1ns / 1ps
module tb_power_mul;
    parameter int N = 1000;
    logic [15:0] a = '0, b = '0;
    wire  [31:0] p;
    int          bad = 0;
    `DUT dut (.a (a), .b (b), .p (p));

    initial begin
`ifdef SDF
        $sdf_annotate(`SDF, dut);
`endif
        #20;
        for (int i = 0; i < N; i++) begin
            if (i == 10) begin $dumpfile("p.vcd"); $dumpvars(1, dut); end
            a = 16'($urandom);
            b = 16'($urandom);
            #9.9 if (p !== 32'(a) * 32'(b)) bad++;
            #0.1;
        end
        $display("DONE %0d 对，算错 %0d 次", N, bad);
        $finish(0);
    end
endmodule
