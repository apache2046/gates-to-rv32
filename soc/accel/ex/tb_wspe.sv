// 练习 wspe 的测试台：16 个单元拼成 4 × 4 的阵列。20 组权重，每组 12 个输入，前一组的最后一个输入后面紧跟着下一组的第一个
`timescale 1ns/1ps
module tb_wspe;
    localparam int N = 4, LEN = 12, TILES = 20;
    logic               clk = 1'b0, load = 1'b0;
    logic [7:0]         held [N+1][N], east [N][N+1];
    logic               swap [N][N+1];
    logic [31:0]        down [N+1][N];
    logic [7:0]         x_left [N], w_top [N];                // 从左边、上面送进阵列的
    logic               swap_left [N];
    logic signed [7:0]  w [TILES][N][N], x [TILES*LEN][N];     // w[哪一组][k][i]，x[第几个输入][k]
    int                 seed = 9, t = 0, n;
    logic signed [31:0] want;
    always #5 clk = ~clk;

    for (genvar k = 0; k < N; k++) begin : g_row
        assign east[k][0] = x_left[k];
        assign swap[k][0] = swap_left[k];
        assign held[0][k] = w_top[k];
        assign down[0][k] = 32'd0;
        for (genvar i = 0; i < N; i++) begin : g_col
            wspe u (.clk, .load, .w_in(held[k][i]), .w_out(held[k+1][i]), .swap_in(swap[k][i]), .swap_out(swap[k][i+1]),
                    .x_in(east[k][i]), .x_out(east[k][i+1]), .sum_in(down[k][i]), .sum_out(down[k+1][i]));
        end
    end

    // 第 t 个周期，左边、上面各送什么。第 n 个输入的第 k 个分量在第 n + k 个周期进第 k 行
    task automatic drive();
        int m, s;
        for (int k = 0; k < N; k++) begin
            m = t - k;
            x_left[k]    = m >= 0 && m < TILES * LEN ? x[m][k] : 8'd0;
            swap_left[k] = m >= 0 && m < TILES * LEN && m % LEN == 0;
        end
        // 第 g 组的权重，在第 g 组开始前的 4 个周期里装，那时第 g − 1 组还在算。最下面的一行先送
        s = t % LEN - (LEN - N);
        load = s >= 0 && t / LEN + 1 < TILES || t < 0;
        for (int i = 0; i < N; i++)
            w_top[i] = t < 0 ? w[0][-t-1][i] : load ? w[t/LEN+1][N-1-s][i] : 8'hxx;
    endtask

    initial begin
        $dumpfile("build/ex_wspe.vcd");
        $dumpvars(0, tb_wspe);
        foreach (w[g, k, i]) w[g][k][i] = 8'($random(seed));
        foreach (x[n, k]) x[n][k] = 8'($random(seed));
        for (t = -N; t < TILES * LEN + 2 * N; t++) begin
            drive();
            @(posedge clk);
            #1;
            for (int i = 0; i < N; i++) begin                  // 第 n 个输入的和，在第 n + N − 1 + i 个周期之后出现在第 i 列底下
                n = t - (N - 1) - i;
                if (n >= 0 && n < TILES * LEN) begin
                    want = 0;
                    for (int k = 0; k < N; k++) want += int'(w[n/LEN][k][i]) * int'(x[n][k]);
                    if (down[N][i] !== want)
                        $fatal(1, "FAIL  wspe：第 %0d 组的第 %0d 个输入，第 %0d 列的和是 %0d，应当是 %0d", n / LEN, n % LEN, i, $signed(down[N][i]), want);
                end
            end
            @(negedge clk);
        end
        $display("PASS  wspe：%0d 组权重，%0d 个输入，中间没有空过一个周期", TILES, TILES * LEN);
        $finish;
    end
endmodule
