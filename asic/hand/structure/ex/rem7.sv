// x 除以 7 的余数，x 有 32 位
// 直接写百分号
module rem7 (
    input  logic [31:0] x,
    output logic [2:0]  r
);
    assign r = 3'(x % 32'd7);
endmodule
