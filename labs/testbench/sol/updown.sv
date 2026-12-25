// 练习 updown 的参考答案：参考模型用 int，先走几个定向的角落，再随机走 2000 步
`timescale 1ns/1ps
module tb_updown;
    logic       clk = 1'b0;
    logic       rst = 1'b1, load = 1'b0, en = 1'b0, up = 1'b0;
    logic [3:0] d = 4'd0, q;

    updown dut (.*);

    always #5 clk = ~clk;

    int want = 0;

    task automatic step(input logic r, input logic l, input logic e, input logic u,
                        input logic [3:0] v);
        rst = r; load = l; en = e; up = u; d = v;
        if (r)      want = 0;
        else if (l) want = int'(v);
        else if (e) begin
            want = u ? want + 1 : want - 1;
            if (want > 15) want = 15;
            if (want < 0)  want = 0;
        end
        @(negedge clk);
        if (int'(q) !== want) begin
            $display("  这一步给的是 rst=%b load=%b en=%b up=%b d=%0d", r, l, e, u, v);
            $display("FAIL  updown：%0d ns，q 是 %0d，应当是 %0d", $time, q, want);
            $fatal(1);
        end
    endtask

    int unsigned r;
    initial begin
        @(negedge clk);
        step(1, 1, 1, 1, 4'd9);                         // rst 要压过所有人
        repeat (18) step(0, 0, 1, 1, 4'd0);             // 一直加：到 15 要停住
        repeat (18) step(0, 0, 1, 0, 4'd0);             // 一直减：到 0 要停住
        step(0, 1, 0, 0, 4'd12);                        // 只有 load
        step(0, 1, 1, 1, 4'd6);                         // load 压过 en
        step(0, 0, 0, 1, 4'd3);                         // 什么都不做
        for (int i = 0; i < 2000; i++) begin
            r = $urandom;
            step(r[4:0] == 5'd0, r[7:5] == 3'd0, r[8], r[14:9] < 6'd40, r[18:15]);
        end
        $display("PASS  updown");
        $finish(0);
    end
endmodule
