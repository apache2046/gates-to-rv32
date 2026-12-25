// 64 位计数器拆成两半：低 32 位数到头时，先把进位存一级，高 32 位下一个周期才加。
// 代价：低一半刚绕回 0 的那个周期里，高一半还没跟上，这时读到的 64 位数是错的
module cnt64 (
    input  logic        clk,
    input  logic        rst,
    output logic [63:0] q
);
    logic carry;
    always_ff @(posedge clk) begin
        if (rst) begin
            q     <= '0;
            carry <= 1'b0;
        end else begin
            q[31:0]  <= q[31:0] + 32'd1;
            carry    <= &q[31:0];
            q[63:32] <= q[63:32] + 32'(carry);
        end
    end
endmodule
