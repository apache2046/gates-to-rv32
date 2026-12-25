// 32 位 LFSR：同样每个周期换一个值，2 的 32 次方减 1 个周期才重复，只是次序看上去是乱的。
module lfsr32 (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] q
);
    always_ff @(posedge clk)
        if (rst) q <= 32'd1;
        else     q <= {q[30:0], q[31] ^ q[21] ^ q[1] ^ q[0]};
endmodule
