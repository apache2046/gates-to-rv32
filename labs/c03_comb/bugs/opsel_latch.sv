// 写错的版本：漏掉了 op = 2'b11 的分支。
// 为了让三件工具都肯往下走，这里用的是老式的 always @*，而不是 always_comb。
module opsel (
    input  logic [1:0] op,
    input  logic [7:0] a, b,
    output logic [7:0] y
);
    always @* begin
        case (op)
            2'b00: y = a + b;
            2'b01: y = a - b;
            2'b10: y = a & b;
        endcase
    end
endmodule
