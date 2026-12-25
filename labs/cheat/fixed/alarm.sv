// 两边都变成 9 位有符号：temp 按符号扩展，limit 前面补 0
module alarm (
    input  logic signed [7:0] temp,
    input  logic        [7:0] limit,
    output logic              hot
);
    assign hot = 9'(temp) > $signed({1'b0, limit});
endmodule
