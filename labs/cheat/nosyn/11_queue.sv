// 队列长度不定，没有对应的电路。换成固定深度的 FIFO
// Yosys：报错
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    logic [7:0] q [$];
    always_ff @(posedge clk) begin
        q.push_back(a);
        y <= q[0];
    end
endmodule
