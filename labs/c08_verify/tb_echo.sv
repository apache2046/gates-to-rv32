// 串口回显的测试台。它扮演“外面的设备”：往 rx 线上一位一位地发，从 tx 线上一位一位地收，
// 不碰被测电路内部的任何信号（只有 overflow 这个端口告诉它哪个字节被丢了）。
// 发送方向每位 8 拍，回显方向每位 16 拍：回显比接收慢一倍，一口气来得太多，FIFO 就会满。
`timescale 1ns/1ps
module tb_echo;
    localparam int  RX_CPB = 8, TX_CPB = 16, DEPTH = 4;
    localparam real RX_BIT = 10.0 * RX_CPB, TX_BIT = 10.0 * TX_CPB;

    logic clk = 1'b0, rst = 1'b1, rx = 1'b1, tx, overflow;

    echo #(.RX_CPB(RX_CPB), .TX_CPB(TX_CPB), .DEPTH(DEPTH)) dut (.*);

`ifdef CHECKER
    // 第三式的检查器原样挂到系统里面的那个 FIFO 上
    fifo_chk #(.WIDTH(8), .DEPTH(DEPTH)) chk (
        .clk, .rst,
        .in_valid(dut.rx_valid),   .in_ready(dut.in_ready),   .in_data(dut.rx_data),
        .out_valid(dut.out_valid), .out_ready(dut.out_ready), .out_data(dut.out_data), .count());
`endif

    always #5 clk = ~clk;

    int unsigned rng = 32'h0EC0_2026;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // ── 记分板：发出去的字节排成队；被丢掉的从队尾拿走；回显回来的应当等于队首 ──
    logic [7:0] expect_q [$];
    int sent = 0, got = 0, dropped = 0, errors = 0;

    task automatic send(input logic [7:0] b);       // 往 rx 线上发一个字节：起始位、8 个数据位、停止位
        expect_q.push_back(b);
        sent++;
        rx = 1'b0;
        #(RX_BIT);
        for (int i = 0; i < 8; i++) begin
            rx = b[i];
            #(RX_BIT);
        end
        rx = 1'b1;
        #(RX_BIT);
    endtask

    task automatic burst(input int n, input int gap_bits);   // 连着发 n 个字节，然后歇 gap_bits 位的时间
        for (int k = 0; k < n; k++) send(8'(rnd()));
        #(RX_BIT * gap_bits);
    endtask

    always @(posedge clk) if (!rst && overflow) begin          // 刚收完的那个字节被丢了：它在队尾
        void'(expect_q.pop_back());
        dropped++;
    end

    initial forever begin : receiver                           // 一直盯着 tx 线
        logic [7:0] b, want;
        @(negedge tx);
        #(TX_BIT / 2);
        for (int i = 0; i < 8; i++) begin
            #(TX_BIT);
            b[i] = tx;
        end
        #(TX_BIT);
        got++;
        if (expect_q.size() == 0) begin
            if (errors < 4) $display("FAIL  %0t：回显了 %h，可是没有等着回显的字节", $time, b);
            errors++;
        end else begin
            want = expect_q.pop_front();
            if (b !== want) begin
                if (errors < 4) $display("FAIL  %0t：第 %0d 个回显是 %h，应为 %h", $time, got, b, want);
                errors++;
            end
        end
    end

    string msg = "Hello, echo!";
    int    dropped_before;
    initial begin
        if ($test$plusargs("wave")) begin
            $dumpfile("build/echo.vcd");
            $dumpvars(0, tb_echo);
        end
        repeat (4) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        #33;                                                    // 外面的设备和这里的时钟没有关系：故意错开一点

        // ① 一句话，字节之间留足间隔
        for (int i = 0; i < msg.len(); i++) begin
            send(msg[i]);
            #(RX_BIT * 14);
        end
        // ② 200 个随机字节，一小串一小串地来（每串 1 到 6 个），串与串之间留够时间
        while (sent < 212) burst(1 + int'(rnd() % 6), 80);
        while (expect_q.size() != 0) @(posedge clk);            // 等回显把队列清空
        #(TX_BIT * 12);
        $display("前两段：发了 %0d 个字节，丢了 %0d 个，回显 %0d 个", sent, dropped, got);
        if (dropped != 0) errors++;
        dropped_before = dropped;

        // ③ 一口气 24 个，中间不停：回显只有一半的速度，FIFO 迟早会满
        burst(24, 0);
        while (expect_q.size() != 0) @(posedge clk);            // 等回显把队列清空
        #(TX_BIT * 12);
        $display("第三段：一口气发了 24 个，丢了 %0d 个，其余的照原来的顺序回显", dropped - dropped_before);
        if (dropped == dropped_before) errors++;

        if (got != sent - dropped) errors++;
        if (errors != 0) $fatal(1, "tb_echo：发 %0d，丢 %0d，回显 %0d，有 %0d 处不对", sent, dropped, got, errors);
        $display("PASS  echo：一共发了 %0d 个字节，回显 %0d 个，内容和顺序全对", sent, got);
        $finish;
    end

    initial begin                                               // 看门狗
        #50_000_000;
        $fatal(1, "tb_echo：超时（发 %0d，回显 %0d）", sent, got);
    end
endmodule
