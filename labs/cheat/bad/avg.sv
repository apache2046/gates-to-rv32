// 求平均：式子里最宽的是 8 位，加法器就是 8 位
module avg_bad (
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = (a + b) >> 1;
endmodule
