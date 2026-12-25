// 进位保存（3:2 压缩）：三个数变成两个，一级全加器的延迟，和位宽无关。最后仍要一个真正的加法器
module csa #(
    parameter int W = 16
) (
    input  logic [W-1:0] x,
    input  logic [W-1:0] y,
    input  logic [W-1:0] z,
    output logic [W-1:0] s,
    output logic [W-1:0] c                      // x + y + z = s + c（都按 W 位算）
);
    assign s = x ^ y ^ z;
    assign c = ((x & y) | (y & z) | (x & z)) << 1;
endmodule
