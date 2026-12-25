// 乘以常数 10。
module mul10 (
    input  logic [15:0] a,
    output logic [19:0] y
);
    assign y = a * 20'd10;
endmodule
