// 留出第 9 位，进位才有地方放
module avg (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = 8'(({1'b0, a} + {1'b0, b}) >> 1);
endmodule
