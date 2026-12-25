// 8 位移位寄存器，一个零件两种用法：
//   并行 → 串行：load 一次装进 8 位，之后每次 shift 从 so 送出一位，最高位在先
//   串行 → 并行：每次 shift 从 si 收进一位，移满 8 次，q 就是完整的 8 位
module shiftreg (
    input  logic       clk,
    input  logic       rst,
    input  logic       load,
    input  logic [7:0] d,
    input  logic       shift,
    input  logic       si,        // 移位时补进最低位的那一位
    output logic [7:0] q,
    output logic       so         // 最高位，也就是下一次移出去的那一位
);
    always_ff @(posedge clk) begin
        if (rst)        q <= '0;
        else if (load)  q <= d;
        else if (shift) q <= {q[6:0], si};
    end

    assign so = q[7];
endmodule
