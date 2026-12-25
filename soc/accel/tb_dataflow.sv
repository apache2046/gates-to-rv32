// 两种 systolic array 做同一件小活：4 × 4 的权重，4 个输入，和标准答案核对，波形写到 build/dataflow.vcd。
// 页面上那个可以一步一步走的动画，用的就是这个波形里的数。
//   +seed=1 换一批数字        +big 用整个 int8 的范围（默认只用 −9 … 9，波形里好认）        +rounds=100 随机地做很多遍
`timescale 1ns/1ps
module tb_dataflow;
    localparam int N = 4;
    logic            clk = 1'b1, rst = 1'b1;
    always #5 clk = ~clk;

    logic signed [7:0]  w [N][N], x [N][N];        // w[i][k]，x[j][k]
    logic signed [31:0] bias [N], want [N][N];     // want[j][i]
    int   seed = 1, rounds = 1, cycle = 0, bad = 0;

    // ── 输出固定：accel_array。a 是权重，b 是输入 ──
    logic [1:0]     op;
    logic           last, shift;
    logic [8*N-1:0] a, b;
    logic [31:0]    res;
    accel_array #(.N(N)) os (.*);

    // ── 权重固定：ws_array ──
    logic            load;
    logic [8*N-1:0]  ws_w, ws_x;
    logic [32*N-1:0] ws_bias, ws_y;
    ws_array #(.N(N)) ws (.clk, .load, .w(ws_w), .x(ws_x), .bias(ws_bias), .y(ws_y));

    always @(posedge clk) cycle <= rst ? 0 : cycle + 1;

    function automatic logic signed [7:0] pick();
        pick = $test$plusargs("big") ? 8'($random(seed)) : 8'(int'($unsigned($random(seed)) % 19) - 9);
    endfunction

    initial begin
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("rounds=%d", rounds)) rounds = 1;
        $dumpfile("build/dataflow.vcd");
        $dumpvars(0, tb_dataflow);
        {op, last, shift, a, b, load, ws_w, ws_x, ws_bias} = '0;
        repeat (2) @(negedge clk);
        repeat (rounds) begin
            for (int i = 0; i < N; i++) begin
                bias[i] = 32'(pick());
                for (int k = 0; k < N; k++) begin w[i][k] = pick(); x[i][k] = pick(); end
            end
            for (int j = 0; j < N; j++)
                for (int i = 0; i < N; i++) begin
                    want[j][i] = bias[i];
                    for (int k = 0; k < N; k++) want[j][i] += 32'(w[i][k]) * 32'(x[j][k]);
                end
            rst = 1'b0;
            fork
                begin                              // 输出固定：4 个周期装偏置，4 个周期送数，第 2N 个周期起挪结果
                    for (int t = 0; t < 4 + N; t++) begin
                        op   = t < 4 ? 2'b01 : 2'b10;
                        last = (t == 3 + N);
                        for (int i = 0; i < N; i++) begin
                            a[8*i +: 8] = t < 4 ? bias[i][8*t +: 8] : w[i][t-4];
                            b[8*i +: 8] = t < 4 ? 8'd0 : x[i][t-4];
                        end
                        @(negedge clk);
                    end
                    {op, last, a, b} = '0;
                    repeat (2 * N - 1) @(negedge clk);
                    shift = 1'b1;
                    for (int j = 0; j < N; j++)
                        for (int i = 0; i < N; i++) begin
                            if (res !== want[j][i]) begin bad++; $display("输出固定：sum[%0d][%0d] 是 %0d，应当是 %0d", j, i, $signed(res), want[j][i]); end
                            @(negedge clk);
                        end
                    shift = 1'b0;
                end
                begin                              // 权重固定：4 个周期装权重，然后一个周期一个输入
                    load = 1'b1;
                    for (int k = N - 1; k >= 0; k--) begin
                        for (int i = 0; i < N; i++) ws_w[8*i +: 8] = w[i][k];
                        @(negedge clk);
                    end
                    load = 1'b0;
                    ws_w = '0;
                    for (int j = 0; j < N; j++) begin
                        for (int k = 0; k < N; k++) begin ws_x[8*k +: 8] = x[j][k]; ws_bias[32*k +: 32] = bias[k]; end
                        @(negedge clk);
                    end
                    {ws_x, ws_bias} = '0;
                end
                begin                              // 第一个输入进去 2N 个周期以后，它的和齐了
                    repeat (N + 2 * N) @(negedge clk);
                    for (int j = 0; j < N; j++) begin
                        for (int i = 0; i < N; i++)
                            if (ws_y[32*i +: 32] !== want[j][i]) begin
                                bad++;
                                $display("权重固定：sum[%0d][%0d] 是 %0d，应当是 %0d", j, i, $signed(ws_y[32*i +: 32]), want[j][i]);
                            end
                        @(negedge clk);
                    end
                end
            join
        end
        if (bad > 0) $fatal(1, "FAIL  dataflow：%0d 个和不对", bad);
        $display("PASS  dataflow：两种阵列各做了 %0d 遍，和标准答案一致", rounds);
        $finish;
    end
endmodule
