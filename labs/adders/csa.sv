// 进位保存（3:2 压缩）：三个数变成两个数，和不变。x + y + z = s + 2c
module csa #(
    parameter int N = 8
) (
    input  logic [N-1:0] x, y, z,
    output logic [N-1:0] s, c
);
    assign s = x ^ y ^ z;                   // 每一位各做各的，位和位之间没有进位
    assign c = (x & y) | (x & z) | (y & z);
endmodule
