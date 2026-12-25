// 当成普通的相等来做：电路里没有 x，问“是不是 x”永远得到“不是”
// Yosys：收下
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    assign y = (a === 8'bx) ? 8'd0 : a;
endmodule
