// 练习 clkdiv 的一份错误答案，用来检验测试台：make ex-clkdiv DUT=bugs/clkdiv__both.sv
module clkdiv #(
    parameter int N = 3
) (
    input  logic clk,
    input  logic rst,
    output logic q
);
    logic [$clog2(N)-1:0] cnt;
    always_ff @(posedge clk or negedge clk) begin
        if (rst) begin
            cnt <= '0;
            q   <= 1'b0;
        end else if (cnt == $clog2(N)'(N - 1)) begin
            cnt <= '0;
            q   <= ~q;
        end else begin
            cnt <= cnt + 1'b1;
        end
    end
endmodule
