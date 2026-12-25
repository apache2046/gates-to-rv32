// 练习 clkdiv 的一份错误答案，用来检验测试台：make ex-clkdiv DUT=bugs/clkdiv__third.sv
module clkdiv #(
    parameter int N = 3
) (
    input  logic clk,
    input  logic rst,
    output logic q
);
    localparam int CW = $clog2(N);
    logic [CW-1:0] cnt;
    always_ff @(posedge clk) begin
        if (rst)                    cnt <= '0;
        else if (cnt == CW'(N - 1)) cnt <= '0;
        else                        cnt <= cnt + 1'b1;
    end
    always_ff @(posedge clk) begin
        if (rst) q <= 1'b0;
        else     q <= (cnt < CW'(N / 2));
    end
endmodule
