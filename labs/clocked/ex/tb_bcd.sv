// bcd 的测试台：两位串起来，低位的 carry 接高位的 en，从 00 数到 99 再回到 00。
// 中间随机地停下来，停的时候两位都不许动
`timescale 1ns/1ps
module tb_bcd;
    logic       clk = 1'b0;
    logic       rst, en, c0, c1;
    logic [3:0] d0, d1;

    bcd ones (.clk(clk), .rst(rst), .en(en), .q(d0), .carry(c0));
    bcd tens (.clk(clk), .rst(rst), .en(c0), .q(d1), .carry(c1));

    always #5 clk = ~clk;

    int n = 0, wraps = 0;
    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/bcd.vcd");
        $dumpvars(0, tb_bcd);
        rst = 1'b1; en = 1'b0;
        @(negedge clk); rst = 1'b0;
        repeat (600) begin
            en = ($urandom % 4 != 0);
            #1 if (en && c1) wraps++;
            @(posedge clk); #1;
            if (en) n = (n + 1) % 100;
            if (int'(d1) * 10 + int'(d0) != n || d0 > 4'd9 || d1 > 4'd9 || $isunknown({d0, d1})) begin
                $display("FAIL  bcd：%0t ns，en=%b，显示 %h%h，应当是 %0d%0d", $time, en, d1, d0, n / 10, n % 10);
                $fatal(1, "十进制数得不对");
            end
            @(negedge clk);
        end
        if (wraps < 3) begin
            $display("FAIL  bcd：600 个周期里高位的 carry 只出现了 %0d 次", wraps);
            $fatal(1);
        end
        $display("PASS  bcd：600 个周期都对，从 99 回到 00 共 %0d 次", wraps);
        $finish;
    end
endmodule
