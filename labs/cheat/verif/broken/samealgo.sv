// 故意写错的一份，用来检验测试台
module avg (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = (a + b) >> 1;
endmodule
