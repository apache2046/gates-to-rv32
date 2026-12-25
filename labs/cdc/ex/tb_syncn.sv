// syncn 的测试台：2、3、4 级各一个，d 在随机的时刻变 300 次，数 q 到第几个上升沿之后跟上。
// 结构对不对（是不是一级接一级），由 make 随后跑的结构检查来看
`timescale 1ns/1ps
module tb_syncn;
    logic clk = 1'b0, d = 1'b0;
    logic q2, q3, q4;

    syncn #(.STAGES(2)) u2 (.clk, .d, .q(q2));
    syncn #(.STAGES(3)) u3 (.clk, .d, .q(q3));
    syncn #(.STAGES(4)) u4 (.clk, .d, .q(q4));

    always #5 clk = ~clk;

    logic [2:0] q;
    assign q = {q4, q3, q2};

    int bad = 0;
    initial begin
        cdc_sim::init();
        repeat (8) @(posedge clk);
        for (int i = 0; i < 300; i++) begin
            #(60.0 + 2.0 + cdc_sim::rnd_ns(6.0));
            @(posedge clk) #(2.0 + cdc_sim::rnd_ns(6.0));           // 离前后两个沿都有 2 ns 以上
            d = ~d;
            for (int e = 1; e <= 5; e++) begin
                @(posedge clk) #1;
                for (int k = 2; k <= 4; k++) begin
                    if ((q[k-2] === d) != (e >= k)) begin
                        bad++;
                        if (bad <= 3 && e < k)  $display("  STAGES = %0d：d 变了之后第 %0d 个上升沿，q 就已经跟上了", k, e);
                        if (bad <= 3 && e >= k) $display("  STAGES = %0d：d 变了之后第 %0d 个上升沿，q 还没有跟上", k, e);
                    end
                end
            end
        end
        if (bad != 0) begin
            $display("FAIL  syncn：q 应当正好在第 STAGES 个上升沿之后跟上，有 %0d 处不对", bad);
            $fatal(1, "级数不对");
        end
        $display("PASS  syncn：2、3、4 级的延迟都对");
        $finish;
    end
endmodule
