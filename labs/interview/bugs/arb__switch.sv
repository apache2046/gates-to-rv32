// 练习 arb 的一份错误答案，用来检验测试台：make ex-arb DUT=bugs/arb__switch.sv
module arb #(
    parameter int N  = 4,
    parameter bit RR = 1'b1
) (
    input  logic         clk,
    input  logic         rst,
    input  logic [N-1:0] req,
    input  logic         ready,
    output logic [N-1:0] grant
);
    logic [N-1:0] mask, hi;
    assign hi    = req & mask;
    assign grant = (|hi) ? (hi & (~hi + 1'b1)) : (req & (~req + 1'b1));
    always_ff @(posedge clk) begin
        if (rst)                        mask <= '0;
        else if (RR && ready && |grant) mask <= ~(grant | (grant - 1'b1));
    end
endmodule
