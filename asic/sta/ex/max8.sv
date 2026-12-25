// 练习 max8：从八个 16 位的数里挑最大的，再和 mask 异或。三层比较全挤在中间一段，最后一段几乎空着。
// 把活分匀，让最短的周期降到 2.50 ns 以下（图快的配方，典型角）。
// 从外面看不许变：in_valid 为 1 的那个沿收下的数，第三个沿之后（含收下的那个沿）从 y 出来，out_valid 陪着它。
module max8 (
    input  logic         clk,
    input  logic         rst,
    input  logic         in_valid,
    input  logic [127:0] x,              // 八个数，第 i 个是 x[16*i +: 16]
    input  logic [15:0]  mask,
    output logic         out_valid,
    output logic [15:0]  y
);
    function automatic logic [15:0] bigger(input logic [15:0] p, input logic [15:0] q);
        bigger = (p > q) ? p : q;
    endfunction

    // 第一段：收下输入
    logic [127:0] x_q;
    logic [15:0]  mask_q;
    logic         v_q;
    always_ff @(posedge clk) begin
        x_q    <= x;
        mask_q <= mask;
        v_q    <= in_valid && !rst;
    end

    // 第二段：两两比，比三层
    logic [15:0] l1 [4];
    logic [15:0] l2 [2];
    logic [15:0] best;
    for (genvar i = 0; i < 4; i++) assign l1[i] = bigger(x_q[32*i +: 16], x_q[32*i+16 +: 16]);
    for (genvar i = 0; i < 2; i++) assign l2[i] = bigger(l1[2*i], l1[2*i+1]);
    assign best = bigger(l2[0], l2[1]);

    logic [15:0] best_q, mask_q2;
    logic        v_q2;
    always_ff @(posedge clk) begin
        best_q  <= best;
        mask_q2 <= mask_q;
        v_q2    <= v_q && !rst;
    end

    // 第三段：只有一排异或
    always_ff @(posedge clk) begin
        y         <= best_q ^ mask_q2;
        out_valid <= v_q2 && !rst;
    end
endmodule
