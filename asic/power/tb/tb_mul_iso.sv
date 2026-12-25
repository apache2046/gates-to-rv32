// 乘法器的测试台，RTL 和门级网表共用。每个周期换一组随机的操作数，每 EVERY 个周期才有一次 en；核对每一次的乘积。
//   +vcd=文件   记下第 20 个周期之后的翻转       +sdf=文件   给每个单元填上延迟
`timescale 1ns/1ps
`ifndef MODE
`define MODE 0
`endif
`ifndef EVERY
`define EVERY 8
`endif
module tb_mul_iso;
    localparam int LAT = (`MODE == 2) ? 2 : 1;            // en 之后第几个沿，y 才是新的乘积
    logic        clk = 1'b0, en = 1'b0;
    logic [15:0] a = 16'd0, b = 16'd0;
    logic [31:0] y, want [3];
    logic        due [3];
    int          bad = 0, checks = 0, seed = 1;             // 固定种子：每次跑出来的操作数都一样
    string       vcd, sdf;

`ifdef NET
    mul_iso dut (.*);
`else
    mul_iso #(.MODE(`MODE)) dut (.*);
`endif
    always #10 clk = ~clk;

    initial begin
        void'($urandom(seed));
        for (int i = 0; i < 3; i++) begin due[i] = 1'b0; want[i] = 32'd0; end
        if ($value$plusargs("sdf=%s", sdf)) $sdf_annotate(sdf, dut);
        for (int n = 0; n < 820; n++) begin
            @(posedge clk);
            #1;                                            // 沿之后 1 ns 才换输入，好比前面还有一级触发器
            for (int i = 2; i > 0; i--) begin due[i] = due[i-1]; want[i] = want[i-1]; end
            due[0]  = en;
            want[0] = a * b;
            if (n == 20 && $value$plusargs("vcd=%s", vcd)) begin $dumpfile(vcd); $dumpvars(1, dut); end
            if (due[LAT-1]) begin
                checks++;
                if (y !== want[LAT-1]) begin bad++; if (bad < 4) $display("第 %0d 个周期：y = %0d，应当是 %0d", n, y, want[LAT-1]); end
            end
            a  = 16'($urandom);
            b  = 16'($urandom);
            en = (n % `EVERY == 3 % `EVERY);
        end
        if (bad == 0 && checks > 0) $display("PASS  mul_iso：MODE = %0d，核对了 %0d 个乘积", `MODE, checks);
        else                        $display("FAIL  mul_iso：%0d 个里错了 %0d 个", checks, bad);
        $finish(0);
    end
endmodule
