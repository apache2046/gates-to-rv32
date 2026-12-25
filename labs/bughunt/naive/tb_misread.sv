// 一份读错规格的测试台：以为 CAPT 记下的是加 1 之后的 COUNT。裁判会怎样对待它？
`timescale 1ns/1ps
module tb_misread;
    logic        clk = 1'b0, rst = 1'b1, we = 1'b0, cap = 1'b0;
    logic [2:0]  addr = 3'd0;
    logic [15:0] wdata = 16'd0, rdata;
    logic        pwm, irq;

    ptimer dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));
    always #5 clk = ~clk;

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0;
        we = 1'b1; addr = 3'd0; wdata = 16'h0001;    // 启动
        @(negedge clk);
        we = 1'b0;
        repeat (6) @(negedge clk);                    // COUNT = 6
        cap = 1'b1;
        @(negedge clk);
        cap = 1'b0; addr = 3'd5;
        #1;
        if (rdata !== 16'd7) begin
            $display("FAIL  misread：COUNT 是 6 的时候捕获，CAPT 读出 %0d，应当是 7", rdata);
            $fatal(1);
        end
        $display("PASS  misread");
        $finish;
    end
endmodule
