// swatch 的测试台（DIV = 3）：自己记着走了多少个周期，用除法算出六位数字，每个周期都比。
// 先核对启、停、清零，再一口气走过 59:59.99，最后随机按键
`timescale 1ns/1ps
module tb_swatch;
    localparam int DIV = 3;
    logic       clk = 1'b0;
    logic       rst, ss, clr;
    logic [3:0] m1, m0, s1, s0, c1, c0;

    swatch #(.DIV(DIV)) dut (.clk(clk), .rst(rst), .ss(ss), .clr(clr),
                             .m1(m1), .m0(m0), .s1(s1), .s0(s0), .c1(c1), .c0(c0));

    always #5 clk = ~clk;

    int          ran = 0, wraps = 0;
    logic        running = 1'b0;
    logic [23:0] want = '0;                                 // 应当显示的六位数字

    task automatic step(input logic p_ss, input logic p_clr, input string what);
        int t;
        ss = p_ss; clr = p_clr;
        @(posedge clk); #1;
        if (p_clr)        ran = 0;
        else if (running) ran++;
        if (p_ss) running = !running;
        if (ran % DIV == 0) begin                           // 只有这时显示才会变，才需要重新算
            t = ran / DIV;                                  // 走了多少个 0.01 秒
            if (t == 360000) begin                          // 60 分钟：绕回 00:00.00
                t = 0; ran = 0; wraps++;
            end
            want = {4'(t / 60000), 4'(t / 6000 % 10), 4'(t / 1000 % 6), 4'(t / 100 % 10), 4'(t / 10 % 10), 4'(t % 10)};
        end
        if ({m1, m0, s1, s0, c1, c0} !== want) begin
            $display("FAIL  swatch（%s）：显示 %h%h:%h%h.%h%h，应当是 %h%h:%h%h.%h%h", what, m1, m0, s1, s0, c1, c0,
                     want[23:20], want[19:16], want[15:12], want[11:8], want[7:4], want[3:0]);
            $fatal(1);
        end
        @(negedge clk);
    endtask

    initial begin
        rst = 1'b1; ss = 1'b0; clr = 1'b0;
        @(negedge clk); rst = 1'b0;
        repeat (20)   step(1'b0, 1'b0, "复位之后应当停着");
        step(1'b1, 1'b0, "按下启动");
        repeat (4000) step(1'b0, 1'b0, "走起来之后");
        step(1'b1, 1'b0, "按下停止");
        repeat (50)   step(1'b0, 1'b0, "停住之后");
        step(1'b0, 1'b1, "停着的时候清零");
        repeat (10)   step(1'b0, 1'b0, "清零之后应当还是停着");
        step(1'b1, 1'b0, "再启动");
        repeat (500)  step(1'b0, 1'b0, "走着");
        step(1'b0, 1'b1, "走着的时候清零");
        repeat (DIV * 360000 + 1000) step(1'b0, 1'b0, "清零之后应当继续走");
        repeat (3000) step($urandom % 50 == 0, $urandom % 200 == 0, "随机按键");
        $display("PASS  swatch：走过 59:59.99 共 %0d 次，此刻显示 %h%h:%h%h.%h%h", wraps, m1, m0, s1, s0, c1, c0);
        $finish;
    end
endmodule
