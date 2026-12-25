// 同一个计数器的两段式写法：先用组合逻辑把“下一个值”算出来，再用一行寄存器把它存下
module counter #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] q
);
    logic [W-1:0] q_next;

    always_comb begin
        q_next = q;                      // 默认：下一个值就是现在的值，也就是不变
        if (rst)     q_next = '0;
        else if (en) q_next = q + 1'b1;
    end

    always_ff @(posedge clk) q <= q_next;
endmodule
