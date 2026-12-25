// 写错的版本：和正确的那一份只差一处
// N × N 个 accel_pe 排成的 systolic array，输出固定。第 (i, j) 个单元算  偏置[i] + Σ a[i][k] × b[j][k]。
//   每个周期从左边送进一列 a（每行一个字节），从上面送进一排 b（每列一个字节），都属于同一个 k。
//   可是数在阵列里每个周期只走一格，所以第 i 行的 a 要晚 i 个周期进场，第 j 列的 b 要晚 j 个周期进场，
//   同一个 k 的两个数才会在第 (i, j) 个单元碰头。这样错开，就在这里做，外面不用操心。
//   送进 last 的那个周期算第 0 个，从第 2N 个周期起，全部 res 都就位，可以开始 shift。
module accel_array #(
    parameter int N = 8
) (
    input  logic           clk,
    input  logic           rst,
    input  logic [1:0]     op,             // 含义见 accel_pe
    input  logic           last,
    input  logic [8*N-1:0] a,              // 第 i 行的字节在 [8*i +: 8]
    input  logic [8*N-1:0] b,              // 第 j 列的字节在 [8*j +: 8]
    input  logic           shift,
    output logic [31:0]    res             // 链的出口。次序：第 0 列从上到下，再第 1 列……
);
    // 单元之间的线：下标 [i][j] 的那一段，接在第 (i, j) 个单元的入口上
    logic [10:0] east  [N][N+1];           // {last, op, a}
    logic [7:0]  south [N+1][N];           // b
    logic [31:0] chain [N*N+1];            // res 串成的链：第 (i, j) 个单元排在第 i + N·j 位
    assign chain[N*N] = 32'd0;
    assign res        = chain[0];

    // ── 错开进场：第 g 行、第 g 列各要一条 g 级的移位寄存器 ──
    for (genvar g = 0; g < N; g++) begin : g_skew
        if (g == 0) begin : g_now
            assign east[0][0]  = {last, op, a[7:0]};
            assign south[0][0] = b[7:0];
        end else begin : g_later
            logic [11*g-1:0] row;          // 新的从低处进来，过 g 个周期到达最高处
            logic [8*g-1:0]  col;
            always_ff @(posedge clk) begin
                row <= rst ? '0 : (11*g)'({row, last, op, a[8*g +: 8]});
                col <= (8*g)'({col, b[8*g +: 8]});
            end
            assign east[g][0]  = row[11*g-1 -: 11];
            assign south[0][g] = b[8*g +: 8];
        end
    end

    // ── 阵列 ──
    for (genvar i = 0; i < N; i++) begin : g_row
        for (genvar j = 0; j < N; j++) begin : g_col
            accel_pe u_pe (
                .clk, .rst, .shift,
                .a_in(east[i][j][7:0]), .op_in(east[i][j][9:8]), .last_in(east[i][j][10]),
                .a_out(east[i][j+1][7:0]), .op_out(east[i][j+1][9:8]), .last_out(east[i][j+1][10]),
                .b_in(south[i][j]), .b_out(south[i+1][j]),
                .res_in(chain[i + N*j + 1]), .res(chain[i + N*j])
            );
        end
    end
endmodule
