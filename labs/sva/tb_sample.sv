// 断言看到的是哪一刻的值？
//   x 在 25 ns 的上升沿上被阻塞赋值改成 1：它和沿上的立即断言抢同一个时刻
//   q 是正常的计数器，用 <= 更新
`timescale 1ns/1ps
module tb_sample;
    logic       clk = 1'b0, x = 1'b0;
    logic [3:0] q = 4'd0;

    always #5 clk = ~clk;                                       // 上升沿：5、15、25、35 …
    always @(posedge clk) q <= q + 4'd1;

    always @(posedge clk) i_before: assert (x == 1'b0) else say("立即断言（写在改 x 的前面）", x);
    always @(posedge clk) if (q == 4'd2) x = 1'b1;          // 图省事：不等下降沿，也不用 <=
    always @(posedge clk) i_after:  assert (x == 1'b0) else say("立即断言（写在改 x 的后面）", x);

`ifdef VERILATOR
    p_x: assert property (@(posedge clk) x == 1'b0) else say("并发断言，采样到的", $sampled(x));

    // 报错时打印的是“现在”的 q，不是断言检查的那个 q
    p_q: assert property (@(posedge clk) q != 4'd3)
        else $display("%2t ns  q 不许是 3：直接打印 %0d，采样到的 %0d", $time, q, $sampled(q));
`endif

    task automatic say(input string who, input logic v);
        $display("%2t ns  %s：x = %b", $time, who, v);
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        #38 $finish;
    end
endmodule
