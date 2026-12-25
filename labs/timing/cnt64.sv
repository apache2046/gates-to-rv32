// 64 位计数器，老老实实一次加完
module cnt64 (
    input  logic        clk,
    input  logic        rst,
    output logic [63:0] q
);
    always_ff @(posedge clk) begin
        if (rst) q <= '0;
        else     q <= q + 64'd1;
    end
endmodule
