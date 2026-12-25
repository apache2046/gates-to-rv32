// 四次乘法轮流用一个乘法块，四个周期做完。
// 复数乘法：(a + jb)(c + jd) = (ac − bd) + j(ad + bc)。
module onemul (
    input  logic               clk,
    input  logic               rst,
    input  logic               start,           // 只来一个周期，这时四个输入有效；下个周期它们可能就变了
    input  logic signed [15:0] a,
    input  logic signed [15:0] b,
    input  logic signed [15:0] c,
    input  logic signed [15:0] d,
    output logic               done,            // 结果有效的那个周期给 1，最多可以晚 8 个周期
    output logic signed [32:0] re,
    output logic signed [32:0] im
);
    logic signed [15:0] a_q, b_q, c_q, d_q, x, y;
    logic signed [31:0] p;
    logic [1:0]         n;                      // 第几次：0 ac，1 bd，2 ad，3 bc
    logic               busy;

    assign x = (n == 2'd0 || n == 2'd2) ? a_q : b_q;
    assign y = (n == 2'd0 || n == 2'd3) ? c_q : d_q;
    assign p = x * y;                           // 全部代码里只有这一个乘号

    always_ff @(posedge clk) begin
        done <= busy && (n == 2'd3) && !rst;
        if (rst) begin
            busy <= 1'b0;
        end else if (start) begin
            {a_q, b_q, c_q, d_q} <= {a, b, c, d};
            {re, im}             <= '0;
            n                    <= 2'd0;
            busy                 <= 1'b1;
        end else if (busy) begin
            case (n)
                2'd0:    re <= re + 33'(p);
                2'd1:    re <= re - 33'(p);
                default: im <= im + 33'(p);
            endcase
            n    <= n + 2'd1;
            busy <= (n != 2'd3);
        end
    end
endmodule
