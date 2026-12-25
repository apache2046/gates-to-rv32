// speed 的测试台。+cycles= 跑多少个周期；+idle 让 en 一直为 0；
// +dump=文件 记录波形，再加 +top 就只记测试台这一层，不进 dut
`timescale 1ns/1ps
module tb_speed;
    parameter int N = 16;
    logic        clk = 1'b0, rst = 1'b1, en = 1'b0;
    logic [31:0] sum;
    int          cycles = 1000;
    string       file;

    speed #(.N(N)) dut (.clk(clk), .rst(rst), .en(en), .sum(sum));

    always #5 clk = ~clk;

    initial begin
        void'($value$plusargs("cycles=%d", cycles));
        if ($value$plusargs("dump=%s", file)) begin
            $dumpfile(file);
            if ($test$plusargs("top")) $dumpvars(1, tb_speed);
            else                       $dumpvars(0, tb_speed);
        end
        repeat (2) @(negedge clk);
        rst = 1'b0;
        en  = !$test$plusargs("idle");
        repeat (cycles) @(negedge clk);
        $display("sum=%h", sum);
        $finish(0);
    end
endmodule
