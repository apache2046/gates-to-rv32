// 串口乘法器的测试台：扮演电脑，只碰 rx 和 tx 两根线。发出一对数，等回来两个字节，拼成 16 位核对。
//   make sim-mulsys                    每位 16 个周期，先三道固定的题，再 20 道随机的
//   make sim-mulsys CPB=104            换一种分频
//   make sim-mulsys PLUS="+n=200 +seed=3"
//   make sim-mulsys PLUS=+log          状态机每换一次状态，打印一行
`timescale 1ns/1ps
module tb_mulsys;
    parameter int CPB = 16;
    localparam int BIT_NS = 10 * CPB;

    logic clk = 1'b0, rst = 1'b1, rx = 1'b1, tx, err;
    int   n = 20, seed = 1, asked = 0, answered = 0, bad = 0;
    int   want [$];                                     // 还没有回音的题：{a, b}
    logic [7:0] hi, lo;
    logic stop1, stop2;
    string note;

    mulsys #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .rx, .tx, .err);

    always #5 clk = ~clk;

    // PLUS=+log：状态每变一次打印一行
    logic log = 1'b0;
    always @(dut.state)
        if (log) $display("  %5.0f ns  state = %0d %s", $realtime, dut.state, dut.state.name());

    task automatic put(input logic [7:0] v);            // 发一个字节
        rx = 1'b0; #(BIT_NS);
        for (int i = 0; i < 8; i++) begin
            rx = v[i]; #(BIT_NS);
        end
        rx = 1'b1; #(BIT_NS);
    endtask

    task automatic get(output logic [7:0] v, output logic stop);    // 收一个字节，在每一位的正中间看
        @(negedge tx);
        #(BIT_NS / 2);
        for (int i = 0; i < 8; i++) #(BIT_NS) v[i] = tx;
        #(BIT_NS) stop = tx;
    endtask

    task automatic ask(input logic [7:0] a, input logic [7:0] b);
        want.push_back({16'd0, a, b});
        asked++;
        put(a);
        put(b);
    endtask

    // 听回音的一方，和发题的一方同时进行
    initial forever begin : listener
        logic [15:0] ab, good;
        get(hi, stop1);
        get(lo, stop2);
        ab   = 16'(want.pop_front());
        good = 16'(ab[15:8]) * 16'(ab[7:0]);
        answered++;
        if ({hi, lo} !== good || !stop1 || !stop2) begin
            note = "";
            if (!stop1 || !stop2) note = "，停止位不是 1";
            if (bad < 4)
                $display("  第 %0d 题 %0d × %0d：应当收到 %h %h，实际 %h %h%s", answered, ab[15:8], ab[7:0],
                         good[15:8], good[7:0], hi, lo, note);
            bad++;
        end
    end

    initial begin
        void'($value$plusargs("n=%d", n));
        void'($value$plusargs("seed=%d", seed));
        log = ($test$plusargs("log") != 0);
        void'($urandom(seed));
        $dumpfile("build/mulsys.vcd");
        $dumpvars(0, tb_mulsys);
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        #(2 * BIT_NS);
        ask(8'd13, 8'd11);
        #(25 * BIT_NS);
        ask(8'd255, 8'd255);
        #(25 * BIT_NS);
        ask(8'd100, 8'd200);
        #(25 * BIT_NS);
        $dumpoff;                                       // 后面一题紧接一题，不等回音，也不记波形
        for (int i = 0; i < n && answered >= asked - 2; i++) begin
            ask(8'($urandom), 8'($urandom));            // 欠下三道没有回音，就不再发了
        end
        #(40 * BIT_NS);
        if (answered < asked) begin
            $display("FAIL  mulsys：发了 %0d 道题，只有 %0d 道有回音", asked, answered);
            $fatal(1);
        end
        if (bad != 0 || err) begin
            $display("FAIL  mulsys：%0d 道题里有 %0d 道不对，err=%b", asked, bad, err);
            $fatal(1);
        end
        rx = 1'b0; #(12 * BIT_NS);                       // 最后故意发坏一帧（停止位是 0）：err 要亮起来，并且一直亮着
        rx = 1'b1; #(30 * BIT_NS);
        if (err !== 1'b1) $fatal(1, "FAIL  mulsys：收到坏的一帧之后，err 应当一直是 1");
        $display("PASS  mulsys：%0d 道题全对（每位 %0d 个周期）", asked, CPB);
        $finish;
    end
endmodule
