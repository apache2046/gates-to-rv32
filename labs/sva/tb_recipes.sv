// 给菜谱里的信号随机赋值，每个周期核对两排计数器：SVA 和寄存器写法必须在同一个周期报同一条
`timescale 1ns/1ps
module tb_recipes;
    logic       clk = 1'b0, rst = 1'b1;
    logic       req = 0, ack = 0, valid = 0, ready = 0, full = 0, push = 0, en = 0;
    logic       start = 0, busy = 0, done = 0, irq = 0, in_v = 0, out_v;
    logic [3:0] data = 0, ask = 0, gnt = 0, q = 0, in_d = 0;
    logic [7:0] out_d;
    logic [1:0] state = 0;

    recipes dut (.*);

    always #5 clk = ~clk;

    // 第 10 条要有一条真的流水线，不过它偶尔会算错或者丢掉一个
    logic [3:0] v = 0, dd [4];
    logic       slip = 0;
    always @(posedge clk) begin
        v     <= {v[2:0], in_v};
        dd[0] <= in_d; dd[1] <= dd[0]; dd[2] <= dd[1];
    end
    assign out_v = v[2] && !slip;
    assign out_d = 8'(dd[2] * dd[2]) ^ 8'(slip);

    int unsigned rng = 32'h1234_5678;
    function automatic logic chance(input int percent);         // 有 percent% 的机会是 1
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return int'(rng % 100) < percent;
    endfunction
    function automatic logic [3:0] often_same(input logic [3:0] now);   // 多数时候不变，免得每个周期都违反
        logic [3:0] fresh;
        fresh = {chance(50), chance(50), chance(50), chance(50)};
        return chance(80) ? now : fresh;
    endfunction

    int  n = 20000, bad = 0;
    string name [1:12] = '{"限期应答", "请求不许撤", "数据不许变", "没请求不授权", "最多授权一个", "满了不许写",
                           "没使能不许变", "一直忙到做完", "脉冲宽一个周期", "3 个周期后出结果", "只走合法的边", "复位后在 IDLE"};

    initial begin
        void'($value$plusargs("n=%d", n));
        repeat (3) @(negedge clk);
        for (int i = 0; i < n; i++) begin
            @(negedge clk);
            for (int k = 1; k <= 12; k++)
                if (dut.ns[k] != dut.nr[k] && bad == 0) begin
                    $display("FAIL  recipes：%0d ns，第 %0d 条，SVA 报了 %0d 次，寄存器写法报了 %0d 次", $time, k, dut.ns[k], dut.nr[k]);
                    bad++;
                end
            rst   = (i % 500) < 2;                              // 每 500 个周期复位一次
            req   = chance(req ? 85 : 25);  ack = chance(25);
            valid = chance(60);  ready = chance(50);  data = often_same(data);
            ask   = often_same(ask) | often_same(gnt);  gnt = chance(80) ? 4'd1 << (rng % 4) : often_same(gnt);
            full  = chance(20);  push = chance(30);
            en    = chance(50);  q = en ? often_same(q) + 4'd1 : often_same(q);
            start = chance(10);  busy = chance(85);  done = chance(20);
            irq   = chance(irq ? 15 : 20);
            in_v  = chance(50);  in_d = often_same(in_d) + 4'(chance(50));  slip = chance(5);
            state = rst ? 2'(chance(5)) : chance(85) ? 2'(chance(50)) : 2'(rng);
        end
        @(negedge clk);
        if (bad != 0) $fatal(1, "recipes：两种写法不一致");
        for (int k = 1; k <= 12; k++) $display("  第 %2d 条  违反 %5d 次，两种写法一致  %s", k, dut.ns[k], name[k]);
        $display("PASS  recipes：%0d 个周期，十二条规矩的两种写法处处相同", n);
        $finish;
    end
endmodule
