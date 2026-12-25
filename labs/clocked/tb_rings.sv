// rings 的测试台：ring 任何时候恰好一个 1，4 个周期一圈；
// john 相邻两个状态只差一位，8 个周期一圈
`timescale 1ns/1ps
module tb_rings;
    logic       clk = 1'b0;
    logic       rst;
    logic [3:0] ring, john, ring0, john0, john_prev;

    rings dut (.clk(clk), .rst(rst), .ring(ring), .john(john));

    always #5 clk = ~clk;

    task automatic bad(input string why);
        $display("FAIL  rings：%0t ns，ring=%b john=%b：%s", $time, ring, john, why);
        $fatal(1);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/rings.vcd");
        $dumpvars(0, tb_rings);
        rst = 1'b1;
        @(posedge clk); #1;
        ring0 = ring; john0 = john; john_prev = john;
        @(negedge clk); rst = 1'b0;
        for (int i = 1; i <= 16; i++) begin
            @(posedge clk); #1;
            if ($countones(ring) != 1)                bad("ring 里不是恰好一个 1");
            if ($countones(john ^ john_prev) != 1)    bad("john 相邻两个状态不是只差一位");
            if ((ring === ring0) != (i % 4 == 0))     bad("ring 不是 4 个周期一圈");
            if ((john === john0) != (i % 8 == 0))     bad("john 不是 8 个周期一圈");
            john_prev = john;
        end
        $display("PASS  rings：ring 4 个状态一圈，john 8 个状态一圈");
        $finish;
    end
endmodule
