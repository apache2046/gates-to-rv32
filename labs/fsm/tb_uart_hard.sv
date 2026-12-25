// uart_tx 的第二个测试台：每个周期都核对 tx 和 ready。七种分频同时测，每种随机发几百个字节。
//   make hard-uart_tx                         默认每种 400 个字节（分频 217 的那一个发 100 个）
//   make hard-uart_tx PLUS="+n=5000 +seed=7"  加量、换种子
//
// 参考模型只有一条队列 line：接下来每个周期 tx 应当是什么。收下一个字节，就把这一帧的
// 10 × CLKS_PER_BIT 个值排进去；每过一个周期取走一个；队列空了，应当是 1。
`timescale 1ns/1ps
module uart_tx_checker #(
    parameter int CPB = 16
) (
    input  logic clk,
    output logic fin,                       // 测完了
    output logic err                        // 发现过不符合参考模型的周期
);
    logic       rst = 1'b1, valid = 1'b0, ready, tx;
    logic [7:0] data = 8'h00;

    uart_tx #(.CLKS_PER_BIT(CPB)) dut (.clk, .rst, .valid, .data, .ready, .tx);

    logic line [$];                         // 参考模型：从下一个周期起，tx 依次应当是什么
    logic took;                             // 这个周期收下了一个字节
    logic want;
    int   n = 400, sent = 0, gap = 0;

    function automatic void push_bit(input logic b);
        for (int k = 0; k < CPB; k++) line.push_back(b);
    endfunction

    task automatic expect_eq(input string name, input logic got, input logic w);
        if (got !== w && !err) begin
            $display("  CLKS_PER_BIT=%0d，%0d ns，第 %0d 个字节：%s=%b，应当是 %b",
                     CPB, $time, sent, name, got, w);
            err = 1'b1;
        end
    endtask

    initial begin
        void'($value$plusargs("n=%d", n));
        if (CPB > 100) n = n / 4;                           // 分频大的很慢，少发一些
        fin = 1'b0; err = 1'b0; took = 1'b0;
        repeat (3) @(negedge clk);
        while (sent < n && !err) begin
            // ── 下降沿：决定这个周期的输入 ──
            @(negedge clk);
            rst = ($urandom_range(0, 5000) == 0);           // 偶尔在一帧中间复位
            if (rst || gap > 0) begin
                valid = 1'b0;
                data  = 8'($urandom);                       // valid 为 0 时 data 随便变，不该有影响
                if (gap > 0) gap--;
            end else if (!valid || took) begin              // 交出去一个，就换下一个
                valid = 1'b1;
                data  = 8'($urandom);
            end
            #1;
            expect_eq("ready", ready, line.size() <= 1);    // 空闲，或者只剩停止位的最后一个周期
            took = valid && ready && !rst;

            // ── 上升沿：参考模型走一步。1 ns 之后核对 tx ──
            @(posedge clk);
            if (line.size() > 0) void'(line.pop_front());
            if (rst) line.delete();
            if (took) begin
                push_bit(1'b0);
                for (int i = 0; i < 8; i++) push_bit(data[i]);
                push_bit(1'b1);
                sent++;
                // 三次里有两次紧接着给下一个，另一次隔 1 到 13 位的时间
                gap = ($urandom_range(0, 2) == 0) ? $urandom_range(1, 13 * CPB) : 0;
            end
            #1;
            want = (line.size() == 0) ? 1'b1 : line[0];
            expect_eq("tx", tx, want);
        end
        fin = 1'b1;
    end
endmodule

module tb_uart_hard;
    localparam int K = 7;
    localparam int CPB [K] = '{2, 3, 5, 8, 16, 29, 217};

    logic         clk = 1'b0;
    logic [K-1:0] fin, err;
    int           seed;

    always #5 clk = ~clk;

    for (genvar g = 0; g < K; g++) begin : g_cpb
        uart_tx_checker #(.CPB(CPB[g])) u (.clk, .fin(fin[g]), .err(err[g]));
    end

    initial begin
        if ($value$plusargs("seed=%d", seed)) void'($urandom(seed));
        wait (&fin);
        if (err != '0) begin
            $display("FAIL  uart_tx 逐周期：有不符合参考模型的周期");
            $fatal(1);
        end
        $display("PASS  uart_tx 逐周期：%0d 种分频，每个周期的 tx 和 ready 都符合参考模型", K);
        $finish;
    end
endmodule
