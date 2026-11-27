// 练习 5.2 参考答案
module lfsr8 (
    input  logic       clk,
    input  logic       rst,
    output logic [7:0] q
);
    always_ff @(posedge clk) begin
        if (rst) q <= 8'h01;
        else     q <= {q[6:0], q[7] ^ q[5] ^ q[4] ^ q[3]};
    end
endmodule
