// 练习 arb 的一份错误答案，用来检验测试台：make ex-arb DUT=bugs/arb__rotate.sv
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
    logic [N-1:0] first, mask, held, hi, pick;     // first：独热，这一轮从哪一家开始找
    assign mask  = ~(first - 1'b1);
    assign hi    = req & mask;
    assign pick  = (|hi) ? (hi & (~hi + 1'b1)) : (req & (~req + 1'b1));
    assign grant = (|held) ? held : pick;
    always_ff @(posedge clk) begin
        if (rst)        held <= '0;
        else if (ready) held <= '0;
        else            held <= grant;
    end
    always_ff @(posedge clk) begin
        if (rst)                        first <= N'(1);
        else if (RR && ready && |grant) first <= {first[N-2:0], first[N-1]};
    end
endmodule
