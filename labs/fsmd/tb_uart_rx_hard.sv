// uart_rx 的验收测试台。发送的一方不用 uart_tx，而是按“真实的时间”改变线上的电平：时刻和接收方的时钟无关，
// 速率可以偏快偏慢。七种分频同时测，随机混合下面这些情形：
//   正常的帧，一帧紧接一帧或者中间空一段      数据位里夹一个很窄的干扰            空闲时冒出一个假的起始位
//   停止位是 0                              线一直被拉低很多位                  一帧发到一半时复位
//   取数据的一方时快时慢，有时一帧都来不及取
//   make hard-uart_rx PLUS="+n=2000 +seed=7"
`timescale 1ns/1ps
module uart_rx_checker #(
    parameter int CPB = 16
) (
    input  logic clk,
    output logic fin,
    output logic err
);
    localparam int  BAD  = 256;                         // 期望队列里的记号：这里应当报一次帧错误
    localparam int  MID  = CPB / 2;
    localparam int  GAP  = (CPB < 32) ? 1 : CPB / 16;
    localparam real CLK  = 10.0;
    localparam real SLOP = (CPB < 8) ? 0.0 : 0.02;      // 发送方的速率最多偏这么多；分频小于 8 时不许偏

    logic       rst = 1'b1, line = 1'b0, ready = 1'b0;
    logic       valid, frame_err, overrun;
    logic [7:0] data;

    uart_rx #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .rx(line), .valid, .data, .ready, .frame_err, .overrun);

    int  want [$];                                      // 接下来应当依次出现的事：字节，或者 BAD
    int  n = 300, frames = 0, good = 0, lost = 0, bads = 0, k, wait_n = 0;
    real len, w;
    logic [7:0] b;

    function automatic real rnd(input real lo, input real hi);
        return lo + (hi - lo) * (real'($urandom_range(0, 1000000)) / 1000000.0);
    endfunction

    task automatic complain(input string what);
        if (!err) $display("  CLKS_PER_BIT=%0d，%0t ns，第 %0d 帧前后：%s", CPB, $time, frames, what);
        err = 1'b1;
    endtask

    // ── 取数据的一方：多数时候很快，偶尔拖上好几帧 ──
    always @(negedge clk) if (!fin) begin
        if (wait_n > 0) begin
            wait_n--;
            ready <= 1'b0;
        end else begin
            ready <= 1'b1;
            if (valid && ready) begin
                ready  <= 1'b0;
                wait_n = ($urandom_range(0, 9) == 0) ? $urandom_range(5 * CPB, 25 * CPB) : $urandom_range(0, 3);
            end
        end
    end

    // ── 监视：每个时钟沿之后看一眼输出，和期望队列对照 ──
    logic       was_valid = 1'b0, was_taken = 1'b0;
    logic [7:0] was_data = 8'd0;
    always @(posedge clk) if (!fin) begin
        was_valid = valid;
        was_taken = valid && ready;
        was_data  = data;
        #1;
        if (rst) begin
            if (valid || frame_err || overrun) complain("复位没有清干净");
            want.delete();
        end else begin
            if (^{valid, frame_err, overrun} === 1'bx) complain("输出是 x");
            if (was_valid && !was_taken && (!valid || data != was_data)) complain("还没有被取走，valid 或 data 就变了");
            if (frame_err) begin
                bads++;
                if (want.size() == 0 || want[0] != BAD) complain("多报了一次帧错误");
                else void'(want.pop_front());
            end
            if (overrun) begin
                lost++;
                if (!was_valid || was_taken) complain("明明有地方放，却报了 overrun");
                if (want.size() == 0 || want[0] == BAD) complain("多报了一次 overrun");
                else void'(want.pop_front());
            end
            if (valid && (!was_valid || was_taken)) begin
                good++;
                if (want.size() == 0)          complain($sformatf("多收了一个字节 %h", data));
                else if (want[0] != int'(data)) complain($sformatf("收到 %h，应当是 %h", data, want[0]));
                if (want.size() != 0) void'(want.pop_front());
            end
        end
    end

    // ── 发送的一方 ──
    task automatic hold(input logic v, input real t);
        line = v;
        #(t);
    endtask

    // 发一帧。noisy：在某个数据位里夹一个比采样间隔还窄的干扰
    task automatic frame(input logic [7:0] v, input logic stop, input logic noisy);
        int  at;
        real x, t;
        at = $urandom_range(0, 7);
        t  = rnd(0.2, 0.95) * GAP * CLK;
        x  = rnd(0.0, 1.0) * (len - t);
        hold(1'b0, len);
        for (int i = 0; i < 8; i++) begin
            if (noisy && i == at) begin
                hold(v[i], x);
                hold(!v[i], t);
                hold(v[i], len - x - t);
            end else begin
                hold(v[i], len);
            end
        end
        if (want.size() != 0) complain("上一帧的结果迟迟没有出来");
        want.push_back(stop ? int'(v) : BAD);
        hold(stop, len);
    endtask

    initial begin
        void'($value$plusargs("n=%d", n));
        if (CPB > 100) n = n / 5;                           // 分频大的很慢，少发一些
        fin = 1'b0; err = 1'b0;
        len = CPB * CLK;
        // 复位结束的时候线是低的：什么也不该收到
        repeat (3) @(negedge clk);
        rst = 1'b0;
        hold(1'b0, 15 * len);
        hold(1'b1, 2 * len);
        while (frames < n && !err) begin
            len = CPB * CLK * (1.0 + rnd(-SLOP, SLOP));
            b   = 8'($urandom);
            k   = $urandom_range(0, 99);
            frames++;
            if (k < 70) begin
                frame(b, 1'b1, 1'b0);
            end else if (k < 78 && CPB >= 8) begin
                frame(b, 1'b1, 1'b1);
            end else if (k < 86 && CPB >= 8) begin              // 假的起始位：不到半位宽
                w = rnd(0.2, real'(MID - GAP) - 1.0) * CLK;
                hold(1'b0, w);
                hold(1'b1, 1.5 * len);
            end else if (k < 92) begin                          // 停止位是 0
                frame(b, 1'b0, 1'b0);
                hold(1'b1, 1.5 * len);
            end else if (k < 96) begin                          // 一直拉低
                hold(1'b0, 9 * len);
                if (want.size() != 0) complain("上一帧的结果迟迟没有出来");
                want.push_back(BAD);
                hold(1'b0, rnd(1.0, 25.0) * len);
                hold(1'b1, 1.5 * len);
            end else begin                                      // 一帧发到一半，复位
                hold(1'b0, len);
                hold(b[0], rnd(0.0, 6.0) * len);
                line = 1'b1;
                @(negedge clk) rst = 1'b1;
                repeat (2) @(negedge clk);
                rst = 1'b0;
                hold(1'b1, 1.5 * len);
            end
            // 一半的时候紧接着发下一帧，另一半空上一小段
            if ($urandom_range(0, 1) == 0) hold(1'b1, rnd(0.0, 3.0) * len);
        end
        hold(1'b1, 3 * len);
        if (want.size() != 0) complain("最后一帧没有收到");
        fin = 1'b1;
    end
endmodule

module tb_uart_rx_hard;
    localparam int K = 7;
    localparam int CPB [K] = '{4, 5, 7, 8, 16, 29, 217};

    logic         clk = 1'b0;
    logic [K-1:0] fin, err;
    int           seed, good [K], lost [K], bads [K], sum [3];

    always #5 clk = ~clk;

    for (genvar g = 0; g < K; g++) begin : g_cpb
        uart_rx_checker #(.CPB(CPB[g])) u (.clk, .fin(fin[g]), .err(err[g]));
        always_comb begin
            good[g] = u.good;
            lost[g] = u.lost;
            bads[g] = u.bads;
        end
    end

    initial begin
        $timeformat(-9, 0, "", 0);
        if ($value$plusargs("seed=%d", seed)) void'($urandom(seed));
        wait (&fin);
        if (err != '0) begin
            $display("FAIL  uart_rx：有不对的地方");
            $fatal(1);
        end
        sum = '{0, 0, 0};
        for (int i = 0; i < K; i++) begin
            sum[0] += good[i];
            sum[1] += lost[i];
            sum[2] += bads[i];
        end
        $display("PASS  uart_rx：%0d 种分频，收对 %0d 个字节，来不及取而丢掉 %0d 个，帧错误 %0d 次，每一件都在该发生的时候发生",
                 K, sum[0], sum[1], sum[2]);
        $finish;
    end
endmodule
