// 串口回显的测试台。它扮演线那头的设备，只碰 rx、tx 和两个报错信号，不看电路内部。
//   driver      往 rx 上一位一位地发
//   monitor     盯着 tx，把线上的高低变回字节
//   scoreboard  发出去的排成队，收回来的和队首比；报告丢了的，从队尾拿走
// 接收方向每位 8 个周期，回显方向每位 16 个：回显比接收慢一倍，一口气来得太多，FIFO 就会满。
//   make echo PLUS=+cov        fifo_cov 原样挂到系统里面的那个 FIFO 上，再数一遍
`timescale 1ns/1ps
module tb_echo;
    localparam int  RX_CPB = 8, TX_CPB = 16, DEPTH = 4;
    localparam real RX_BIT = 10.0 * RX_CPB, TX_BIT = 10.0 * TX_CPB;       // 一位有多少 ns

    logic clk = 1'b0, rst = 1'b1, rx = 1'b1, tx, overflow, frame_err;

    echo #(.RX_CPB(RX_CPB), .TX_CPB(TX_CPB), .DEPTH(DEPTH)) dut (.*);

    fifo_cov #(.DEPTH(DEPTH)) cov (
        .clk, .rst,
        .in_valid(dut.in_valid),   .in_ready(dut.in_ready),
        .out_valid(dut.out_valid), .out_ready(dut.out_ready));

    always #5 clk = ~clk;

    int unsigned rng = 32'h0EC0_2026;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // ── scoreboard ──
    logic [7:0] expect_q [$];
    int         sent = 0, got = 0, dropped = 0, errors = 0;

    task automatic fail(input string why);
        if (errors < 3) $display("  %0d ns，%s", $time, why);
        errors++;
    endtask

    always @(posedge clk) if (!rst) begin
        if (overflow) begin                         // 刚收完的那个字节被丢了：它在队尾
            void'(expect_q.pop_back());
            dropped++;
        end
        if (frame_err) fail("frame_err 为 1，可是发的停止位都是对的");
    end

    // ── driver：起始位、8 个数据位（低位先发）、停止位 ──
    task automatic send(input logic [7:0] b);
        rx = 1'b0;
        #(RX_BIT);
        for (int i = 0; i < 8; i++) begin
            rx = b[i];
            #(RX_BIT);
        end
        rx = 1'b1;
        #(RX_BIT / 2);
        expect_q.push_back(b);                      // 到停止位的中间才记账：接收器也是这时候才算收完
        sent++;
        #(RX_BIT / 2);
    endtask

    // ── monitor：等到起始位，到每一位的正中间看一眼 ──
    logic [7:0] b, want;
    initial forever begin
        @(negedge tx);
        #(TX_BIT / 2);
        for (int i = 0; i < 8; i++) begin
            #(TX_BIT);
            b[i] = tx;
        end
        #(TX_BIT);
        if (tx !== 1'b1) fail("停止位不是 1");
        got++;
        if (expect_q.size() == 0) begin
            fail($sformatf("回显了 %h，可是没有等着回显的字节", b));
        end else begin
            want = expect_q.pop_front();
            if (b !== want) fail($sformatf("第 %0d 个回显是 %h，应当是 %h", got, b, want));
        end
    end

    task automatic drain();                         // 等回显把队列清空
        while (expect_q.size() != 0) @(posedge clk);
        #(TX_BIT * 12);
    endtask

    string msg = "Hello, echo!";
    int    early;
    initial begin
        if ($test$plusargs("wave") != 0) begin
            $dumpfile("build/echo.vcd");
            $dumpvars(0, tb_echo);
        end
        repeat (4) @(negedge clk);
        rst = 1'b0;
        #2033;                                      // 外面的设备和这里的时钟没有关系：故意错开一点

        // ① 一句话，字节之间留足间隔
        for (int i = 0; i < msg.len(); i++) begin
            send(msg[i]);
            #(RX_BIT * 14);
        end
        // ② 200 个随机字节，一小串一小串地来（每串 1 到 5 个），串与串之间留够时间
        while (sent < 212) begin
            for (int k = int'(rnd() % 5); k >= 0; k--) send(8'(rnd()));
            #(RX_BIT * 80);
        end
        drain();
        $display("① ② 发了 %0d 个字节，丢了 %0d 个，回显 %0d 个", sent, dropped, got);
        if (dropped != 0) fail("间隔足够，不该丢");

        // ③ 一口气 24 个，中间不停：回显只有一半的速度，迟早跟不上
        early = dropped;
        for (int k = 0; k < 24; k++) send(8'(rnd()));
        drain();
        $display("③ 一口气发了 24 个，报告丢了 %0d 个，其余的照原来的次序回显", dropped - early);
        if (dropped == early) fail("应当丢，却没有报告");

        if (got != sent - dropped) fail($sformatf("发 %0d，丢 %0d，回显 %0d，账对不上", sent, dropped, got));
        if ($test$plusargs("cov") != 0) cov.report();
        if (errors != 0) begin
            $display("FAIL  echo：%0d 处不对", errors);
            $fatal(1);
        end
        $display("PASS  echo：发了 %0d 个，回显 %0d 个，内容和次序全对", sent, got);
        $finish(0);
    end

    // ── 看门狗：等不到回显的时候，drain() 会一直等下去 ──
    initial begin
        #1_000_000;
        $display("FAIL  echo：超时。发了 %0d 个，丢了 %0d 个，回显 %0d 个", sent, dropped, got);
        $fatal(1);
    end
endmodule
