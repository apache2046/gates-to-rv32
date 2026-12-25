// LFSR 的测试：4 位的画波形，16 位的数一数走多少步才重复
`timescale 1ns/1ps
module tb_lfsr;
    logic        clk = 1'b0, rst = 1'b1, en = 1'b0;
    logic [3:0]  q4;
    logic [15:0] q16;
    logic        seen [65536];                   // 哪些状态已经走过
    int          steps;

    lfsr #(.W(4), .TAPS(4'hC)) u4 (.clk(clk), .rst(rst), .en(en), .q(q4));       // x^4 + x^3 + 1
    lfsr                      u16 (.clk(clk), .rst(rst), .en(en), .q(q16));

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/lfsr.vcd");
        $dumpvars(0, clk, rst, en, q4);
        for (int i = 0; i < 65536; i++) seen[i] = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0; en = 1'b1;
        #1;
        // 4 位：第 15 步回到出发点，中间不重复
        for (int i = 1; i <= 15; i++) begin
            @(posedge clk); #1;
            if ((q4 == 4'd1) !== (i == 15) || q4 == 4'd0) begin
                $display("FAIL  lfsr：4 位的在第 %0d 步是 %b", i, q4);
                $fatal(1, "周期不对");
            end
        end
        // 16 位：从现在的状态开始数，直到第一次遇到走过的状态
        steps = 0;
        while (!seen[q16]) begin
            seen[q16] = 1'b1;
            steps = steps + 1;
            @(posedge clk); #1;
        end
        if (steps != 65535 || seen[0]) begin
            $display("FAIL  lfsr：16 位的走了 %0d 步就重复了，应当是 65535 步", steps);
            $fatal(1, "周期不对");
        end
        $display("PASS  lfsr：4 位的 15 步一圈，16 位的 %0d 步一圈，都没有经过全 0", steps);
        $finish;
    end
endmodule
