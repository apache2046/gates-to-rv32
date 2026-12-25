// clk_a 域的计数值每隔几个周期加 1，clk_b 域每个周期读一次。读到的只应该是刚才那一小段时间里真的出现过的值。
//   PLUS="+every=1"      每个周期都加（默认每 16 个周期加一次）       PLUS="+late=12"   第 0 根线晚到 12 ns
`timescale 1ns/1ps
module tb_cnt_cross;
    localparam int W = 4;
    logic         clk_a = 1'b0, clk_b = 1'b0, rst_a = 1'b1, inc = 1'b0;
    logic [W-1:0] cnt_a, cnt_b;
    int           every = 16;

    cnt_cross #(.W(W)) dut (.clk_a, .rst_a, .inc, .cnt_a, .clk_b, .cnt_b);

    localparam real TB = 7.3;
    always #5.0    clk_a = ~clk_a;          // 100 MHz
    always #(TB/2) clk_b = ~clk_b;          // 约 137 MHz，和 clk_a 没有整数关系

    int cyc = 0;
    always @(negedge clk_a) begin
        cyc++;
        inc = !rst_a && (cyc % every == 0);
    end

    // 发送端的计数值什么时候变成了多少，都记下来
    logic [W-1:0] vals  [$];
    real          times [$];
    always @(cnt_a) begin
        vals.push_front(cnt_a);
        times.push_front($realtime);
        if (vals.size() > 32) begin
            void'(vals.pop_back());
            void'(times.pop_back());
        end
    end

    // 从 since 到现在，发送端有没有过 v 这个值
    function automatic bit had(input logic [W-1:0] v, input real since);
        for (int i = 0; i < vals.size(); i++) begin
            if (vals[i] === v)    return 1'b1;
            if (times[i] < since) return 1'b0;      // 再往前的那些，since 之前就已经过去了
        end
        return 1'b0;
    endfunction

    int reads = 0, bad = 0;
    bit on    = 1'b0;
    always @(posedge clk_b) begin
        #0.5;
        if (on) begin
            reads++;
            // 现在看到的，是一个周期以前采进第一级的；那个沿采到的，最早可以是窗口之前、再加上线上走的时间之前的值
            if (!had(cnt_b, $realtime - (0.5 + TB + cdc_sim::window + cdc_sim::late0))) begin
                bad++;
                if (bad <= 4) $display("  发送端从 %0d（%b）变到 %0d（%b），接收端读到了 %0d（%b）", vals[1], vals[1], vals[0], vals[0], cnt_b, cnt_b);
                if (bad == 1) begin
                    #40 $dumpoff;
                end
            end
        end
    end

    initial begin
        void'($value$plusargs("every=%d", every));
        cdc_sim::init();
        $dumpfile("build/cnt_cross.vcd");
        $dumpvars(0, tb_cnt_cross);
        repeat (4) @(negedge clk_a);
        rst_a = 1'b0;
        repeat (8) @(posedge clk_b);
        on = 1'b1;
        repeat (6400) @(posedge clk_a);
        $display("接收端读了 %0d 次，读到“发送端从来没有过的值” %0d 次", reads, bad);
        if (bad != 0) begin
            $display("FAIL  cnt_cross：读到了不存在的计数值");
            $fatal(1, "几位没有同时到");
        end
        $display("PASS  cnt_cross");
        $finish;
    end
endmodule
