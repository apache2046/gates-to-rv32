// 10a = 8a + 2a：移位不要钱，只剩一次加法。
module mul10_add (
    input  logic [15:0] a,
    output logic [19:0] y
);
    assign y = {1'b0, a, 3'b000} + {3'b000, a, 1'b0};
endmodule
