// cnt64 的测试台：把计数器直接拨到低 32 位快要绕回的地方，看绕回前后几个周期读到的 64 位数。
// 一次加完的版本每个周期都要对；拆成两半的版本允许恰好一个周期不对（加 +late）
`timescale 1ns/1ps
module tb_cnt64;
    logic        clk = 1'b0, rst = 1'b1;
    logic [63:0] q, want;
    int          bad = 0, allow;
    string       mark;

    cnt64 dut (.clk(clk), .rst(rst), .q(q));

    always #5 clk = ~clk;

    initial begin
        if ($test$plusargs("late")) allow = 1; else allow = 0;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        want = 64'h0000_0007_FFFF_FFFC;
        force dut.q = want;                        // 只在仿真里能这样做：等它自己数到这里，100 MHz 也要 5 分多钟
        #1 release dut.q;
        repeat (8) begin
            @(posedge clk); #1;
            want++;
            if (q === want) mark = ""; else mark = "   ← 高一半还没跟上";
            $display("  q = %h_%h%s", q[63:32], q[31:0], mark);
            if (q !== want) bad++;
        end
        if (bad != allow) begin
            $display("FAIL  cnt64：8 个周期里有 %0d 个不对，应当是 %0d 个", bad, allow);
            $fatal(1);
        end
        $display("PASS  cnt64：8 个周期里有 %0d 个周期读到的数不对", bad);
        $finish;
    end
endmodule
