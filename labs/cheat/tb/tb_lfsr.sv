// LFSR：跑满一整圈，看多少拍才回到起点
`timescale 1ns/1ps
module tb_lfsr;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    logic rst = 1'b1;
    logic [15:0] q;
    lfsr16 dut (.clk, .rst, .en(1'b1), .q);

    int n = 0, zeros = 0;
    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        do begin
            @(negedge clk);
            n++;
            if (q == 16'd0) zeros++;
        end while (q !== 16'h0001 && n < 70000);
        if (n != 65535 || zeros != 0) begin
            $display("FAIL  tb_lfsr：%0d 拍后回到起点（应当 65535），出现全 0 %0d 次", n, zeros);
            $fatal(1);
        end
        $display("PASS  tb_lfsr：65535 拍才回到起点，从没有出现全 0");
        $finish;
    end
endmodule
