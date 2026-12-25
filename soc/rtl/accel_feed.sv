// 喂数：每个周期从两片缓冲里各读出一列，送进阵列。外层是一组组输入，里层是一组组权重，每一对算出 N × N 个结果。
//   每一对先送 4 个字节的偏置，再送 k 个字节的权重和输入。数没有装好，或者上一对的结果还没有送走，就空着等，
//   空着的周期里 op 是 0，阵列原地不动，所以在哪里等都不会算错。
module accel_feed #(
    parameter int N     = 8,
    parameter int DEPTH = 512
) (
    input  logic                     clk,
    input  logic                     rst,
    input  logic                     go,
    input  logic [$clog2(DEPTH):0]   k_words,
    input  logic [15:0]              x_rows,
    input  logic [15:0]              w_rows,
    input  logic [15:0]              x_tiles,
    input  logic [15:0]              w_tiles,
    input  logic [7:0]               x_slots,
    input  logic [7:0]               w_slots,
    input  logic                     resident,
    // 装载的那一边
    input  logic                     x_have,
    input  logic                     w_have,
    output logic                     x_free,
    output logic                     w_free,
    // 读缓冲
    output logic [$clog2(DEPTH)-1:0] x_raddr,
    output logic [$clog2(DEPTH)-1:0] w_raddr,
    output logic [1:0]               rbyte,
    // 阵列。比读地址晚两个周期，正好和缓冲里读出来的数对齐
    output logic [1:0]               op,
    output logic                     last,
    // 收结果的那一边
    input  logic                     out_busy,     // 上一对的结果还没有全部离开阵列
    output logic                     take,         // 最后一列送出去了：准备收结果
    output logic [$clog2(N):0]       take_rows,    // 这一对里有几行权重、几个输入是真的，其余是凑数的
    output logic [$clog2(N):0]       take_cols,
    // 状态
    output logic                     active,
    output logic                     step,         // 这个周期送了一列
    output logic                     wait_in,      // 这个周期空着：数还没有装好
    output logic                     wait_out      //               结果还没有送走
);
    localparam int LN = $clog2(N);
    localparam int AW = $clog2(DEPTH);

    logic [AW+2:0] n;                              // 这一对的第几个字节：0 – 3 是偏置，后面是 k 个权重
    logic          bias, at_end;
    assign bias   = (n[AW+2:2] == '0);
    assign at_end = (n == {k_words, 2'b11});       // k + 3

    assign wait_in  = active && !(x_have && w_have);
    assign wait_out = active && x_have && w_have && at_end && out_busy;
    assign step     = active && x_have && w_have && !(at_end && out_busy);
    assign take     = step && at_end;

    // ── 走到第几组 ──
    logic [15:0]   xt, wt, x_left, w_left;         // 组号；从这一组起还剩几行
    logic          w_end;
    logic [7:0]    x_slot, w_slot, w_limit;
    logic [AW-1:0] x_base, w_base;                 // 这一组在缓冲的哪里
    assign w_end   = (wt == w_tiles - 16'd1);
    assign w_free  = take;
    assign x_free  = take && w_end;
    assign w_limit = resident ? w_tiles[7:0] : w_slots;        // 常驻时，用完最后一组就回到第一组

    assign take_rows = (w_left >= 16'(N)) ? (LN+1)'(N) : w_left[LN:0];
    assign take_cols = (x_left >= 16'(N)) ? (LN+1)'(N) : x_left[LN:0];

    // ── 读缓冲：W 的行首是偏置，X 没有偏置，所以晚一个字 ──
    assign w_raddr = w_base + n[AW+1:2];
    assign x_raddr = x_base + n[AW+1:2] - 1'b1;
    assign rbyte   = n[1:0];

    logic [2:0] wait1;                             // {last, op} 先等一个周期：RAM 在读
    always_ff @(posedge clk) begin
        wait1      <= (rst || !step) ? 3'b000 : {take, bias ? 2'b01 : 2'b10};
        {last, op} <= rst ? 3'b000 : wait1;
        if (rst) begin
            active <= 1'b0;
            {n, xt, wt, x_left, w_left, x_slot, w_slot, x_base, w_base} <= '0;
        end else if (go) begin
            active <= 1'b1;
            {n, xt, wt, x_slot, w_slot, x_base, w_base} <= '0;
            x_left <= x_rows;
            w_left <= w_rows;
        end else if (step) begin
            n <= at_end ? '0 : n + 1'b1;
            if (take) begin
                wt     <= w_end ? '0 : wt + 16'd1;
                w_left <= w_end ? w_rows : w_left - 16'(N);
                w_slot <= (w_slot == w_limit - 8'd1) ? '0 : w_slot + 8'd1;
                w_base <= (w_slot == w_limit - 8'd1) ? '0 : w_base + k_words[AW-1:0] + 1'b1;
            end
            if (x_free) begin
                xt     <= xt + 16'd1;
                x_left <= x_left - 16'(N);
                x_slot <= (x_slot == x_slots - 8'd1) ? '0 : x_slot + 8'd1;
                x_base <= (x_slot == x_slots - 8'd1) ? '0 : x_base + k_words[AW-1:0];
                if (xt == x_tiles - 16'd1) active <= 1'b0;
            end
        end
    end
endmodule
