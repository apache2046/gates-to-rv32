// 线性反馈移位寄存器（LFSR）
module lfsr #(
    parameter int           W    = 16,
    parameter logic [W-1:0] TAPS = 16'hD000
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         en,
    output logic [W-1:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= {{(W - 1){1'b0}}, 1'b1};
        else if (en) q <= {q[W-2:0], ^(q & TAPS)};
    end
endmodule
