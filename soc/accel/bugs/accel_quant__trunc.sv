// 写错的版本：和正确的那一份只差一处
// 舍入：把 32 位的和变回 8 位。 out = 夹住( 四舍五入( acc × mult ÷ 2^shift ) + zero )
//   “乘以一个小数”写成“乘以一个 16 位整数，再右移”。加上零点以后超出 −128 … 127 的，夹在边界上，这叫饱和。
//   分三个周期做，每个周期都能进一个数。in_tag 是跟着数一起走的几位，原样交出去。
module accel_quant #(
    parameter int TAG = 1
) (
    input  logic           clk,
    input  logic           rst,
    input  logic [15:0]    mult,                   // 无符号
    input  logic [5:0]     shift,                  // 1 – 47
    input  logic [7:0]     zero,                   // 零点，有符号
    input  logic           in_valid,
    input  logic [31:0]    acc,                    // 有符号
    input  logic [TAG-1:0] in_tag,
    output logic           out_valid,
    output logic [7:0]     out,
    output logic [TAG-1:0] out_tag,
    output logic           busy                    // 里面还有没交出去的数
);
    logic signed [47:0] prod;                      // 32 位有符号 × 16 位无符号，积是 48 位有符号
    logic signed [48:0] half, scaled, moved;
    logic               v1, v2;
    logic [TAG-1:0]     tag1, tag2;
    assign half  = 49'sd1 <<< (shift - 6'd1);
    assign moved = scaled + 49'($signed(zero));
    assign busy  = v1 || v2 || out_valid;

    always_ff @(posedge clk) begin
        prod   <= 48'($signed(acc)) * 48'($signed({1'b0, mult}));     // 第 1 个周期：相乘
        scaled <= 49'(prod) >>> shift;                                // 第 2 个周期：先加半格再右移，就是四舍五入
        if      (moved > 49'sd127)  out <= 8'h7f;                     // 第 3 个周期：加零点，饱和
        else if (moved < -49'sd128) out <= 8'h80;
        else                        out <= moved[7:0];
        {out_tag, tag2, tag1}   <= {tag2, tag1, in_tag};
        {out_valid, v2, v1}     <= rst ? 3'b000 : {v2, v1, in_valid};
    end
endmodule
