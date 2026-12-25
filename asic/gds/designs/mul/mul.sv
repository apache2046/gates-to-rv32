// 无符号乘法器，进出各有一排触发器：a、b 给进来，两个周期之后 p 是它们的积。
// 代码只有几行，摊开却有几百个单元，而且到处交叉连线。拿它来试流程的几个旋钮，一次不到两分钟。
module mul #(
    parameter int W = 8
) (
    input  logic           clk,
    input  logic [W-1:0]   a,
    input  logic [W-1:0]   b,
    output logic [2*W-1:0] p
);
    logic [W-1:0] a_q, b_q;

    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
        p   <= a_q * b_q;
    end
endmodule
