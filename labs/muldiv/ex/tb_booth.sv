`timescale 1ns/1ps
// 8 位有符号乘法，65536 对全部试一遍。标准答案不用乘法：b 从 −128 开始，每大 1，积就多一个 a
module tb_booth;
    logic [7:0]         a, b;
    logic [15:0]        p;
    logic signed [15:0] ax, want;
    int                 bad = 0;

    booth #(.N(8)) dut (.a(a), .b(b), .p(p));

    initial begin
        for (int i = 0; i < 256; i++) begin
            a    = i[7:0];
            ax   = {{8{a[7]}}, a};
            want = -(ax <<< 7);
            for (int j = -128; j < 128; j++) begin
                b = j[7:0];
                #1;
                if (p !== want) begin
                    if (bad < 4)
                        $display("  %0d × %0d 得到 %0d，应当是 %0d",
                                 $signed(a), $signed(b), $signed(p), want);
                    bad++;
                end
                want += ax;
            end
        end
        if (bad != 0) begin
            $display("FAIL  booth：65536 组里错了 %0d 组", bad);
            $fatal(1);
        end
        $display("PASS  booth：65536 组全部正确");
        $finish;
    end
endmodule
