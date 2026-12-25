// 小数没有对应的电路，改用定点数
// Yosys：报错
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    real r;
    always_comb begin
        r = a * 0.5;
        y = 8'(int'(r));
    end
endmodule
