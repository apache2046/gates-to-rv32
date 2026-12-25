// 找错之四的参考答案：进位提前一步备好
module hunt4 #(
    parameter int N = 16
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           en,
    output logic [2*N-1:0] count
);
    logic [N-1:0] lo, hi;
    logic         carry;                    // lo 是全 1 的时候为 1：下一次计数，高半边要跟着进一

    always_ff @(posedge clk) begin
        if (rst) begin
            lo    <= '0;
            hi    <= '0;
            carry <= 1'b0;
        end else if (en) begin
            lo    <= lo + 1'b1;
            // 还差一步就满：lo 变成全 1 的那个沿，carry 正好同时变成 1
            carry <= (lo == {{(N-1){1'b1}}, 1'b0});
            if (carry) hi <= hi + 1'b1;
        end
    end

    assign count = {hi, lo};
endmodule
