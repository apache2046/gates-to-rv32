// 余数：直接写百分号
module mod3 (
    input  logic [31:0] x,
    output logic [1:0]  r
);
    assign r = 2'(x % 32'd3);
endmodule
