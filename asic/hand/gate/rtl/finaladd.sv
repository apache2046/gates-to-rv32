// 乘法器最后那个加法器应当算的东西。证明时把它单独从网表里剪下来，和这里比
module finaladd #(
    parameter int S    = 0,             // 最低 S 列已经加到只剩一位，那里的 y 不算数
    parameter bit FLIP = 0              // 压缩树算的是反码时，最后一级要反回来
) (
    input  logic [63:0] x, y,
    output logic [63:0] p
);
    logic [63:0] sum;
    assign sum = x + ((y >> S) << S);
    assign p   = FLIP ? ~sum : sum;
endmodule
