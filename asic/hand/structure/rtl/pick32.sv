// 32 位寄存器，每个周期从两路里存一路：流水线里到处是这样的寄存器
module pick32 (
    input  logic        clk,
    input  logic        s,
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic [31:0] q
);
    always_ff @(posedge clk) q <= s ? a : b;
endmodule
