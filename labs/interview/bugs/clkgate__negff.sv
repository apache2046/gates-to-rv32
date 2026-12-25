// 练习 clkgate 的一份错误答案，用来检验测试台：make ex-clkgate DUT=bugs/clkgate__negff.sv
module clkgate (
    input  logic clk,
    input  logic en,
    output logic gclk
);
    logic en_q = 1'b0;
    always_ff @(negedge clk) en_q <= en;
    assign gclk = clk & en_q;
endmodule
