// 32 位计数器。
module cnt32 (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] q
);
    always_ff @(posedge clk)
        if (rst) q <= 32'd0;
        else     q <= q + 32'd1;
endmodule
