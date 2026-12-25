// 复位之后数 5 个周期，从头到尾没有碰过 set。写这份测试台的人以为“默认就是慢速”，所以期望 5
`timescale 1ns/1ps
module tb_xopt;
    logic       clk = 1'b0, rst = 1'b1, set = 1'b0, fast = 1'b0;
    logic [3:0] q;

    xopt dut (.clk(clk), .rst(rst), .set(set), .fast(fast), .q(q));

    always #5 clk = ~clk;

    initial begin
        $dumpfile("build/xopt.vcd");
        $dumpvars(0, tb_xopt);
        repeat (2) @(negedge clk);
        rst = 1'b0;
        repeat (5) @(negedge clk);
        $display("复位后 5 个周期：q = %b", q);
        if (q !== 4'd5) begin
            $display("FAIL  xopt：应当是 0101");
            $fatal(1);
        end
        $display("PASS  xopt");
        $finish(0);
    end
endmodule
