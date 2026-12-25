// 有符号数除以 4，直接写除号
module sdiv4 (
    input  logic signed [15:0] a,
    output logic signed [15:0] y
);
    assign y = a / 16'sd4;
endmodule
