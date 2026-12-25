// 另一种 systolic array：权重固定。加速器里没有用它，放在这里是为了和 accel_array 对照。
//   第 (k, i) 个单元里放着权重 w[i][k]。输入的第 k 个分量从左边进第 k 行，往右走；
//   和从上面进来，每往下一格多加一项，从第 i 列的底下出来时就是 偏置[i] + Σ w[i][k] × x[k]。
//   一个输入占一个周期，一个接一个地进，不用停；换一组权重要一行一行往下挤，用 N 个周期。
module ws_array #(
    parameter int N = 4
) (
    input  logic            clk,
    input  logic            load,          // 1：权重往下挪一行，新的一行从最上面进来。最下面那一行（k = N−1）先送
    input  logic [8*N-1:0]  w,             // 第 i 列的字节在 [8*i +: 8]
    input  logic [8*N-1:0]  x,             // 一个输入的 N 个分量，同时交进来
    input  logic [32*N-1:0] bias,          // 每列一个
    output logic [32*N-1:0] y              // 2N 个周期以后，这个输入的 N 个和同时出来
);
    logic [7:0]  east [N][N+1];            // 往右走的输入
    logic [7:0]  held [N+1][N];            // 往下传的权重
    logic [31:0] down [N+1][N];            // 往下走的和

    for (genvar g = 0; g < N; g++) begin : g_edge
        // 和走到第 k 行要用 k 个周期，所以输入的第 k 个分量晚 k 个周期进场；第 i 列的偏置同理，晚 i 个周期
        if (g == 0) begin : g_now
            assign east[0][0] = x[7:0];
            assign down[0][0] = bias[31:0];
        end else begin : g_later
            logic [8*g-1:0]  xq;
            logic [32*g-1:0] bq;
            always_ff @(posedge clk) begin
                xq <= (8*g)'({xq, x[8*g +: 8]});
                bq <= (32*g)'({bq, bias[32*g +: 32]});
            end
            assign east[g][0] = xq[8*g-1 -: 8];
            assign down[0][g] = bq[32*g-1 -: 32];
        end
        assign held[0][g] = w[8*g +: 8];
        // 第 0 列的和最先到底，等一等后面的列，凑齐了一起交出去
        logic [32*(N-g)-1:0] yq;
        always_ff @(posedge clk) yq <= (32*(N-g))'({yq, down[N][g]});
        assign y[32*g +: 32] = yq[32*(N-g)-1 -: 32];
    end

    for (genvar k = 0; k < N; k++) begin : g_row
        for (genvar i = 0; i < N; i++) begin : g_col
            ws_pe u_pe (
                .clk, .load, .w_in(held[k][i]), .held(held[k+1][i]),
                .x_in(east[k][i]), .x_out(east[k][i+1]), .sum_in(down[k][i]), .sum_out(down[k+1][i])
            );
        end
    end
endmodule
