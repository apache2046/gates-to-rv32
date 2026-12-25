// 练习 s2p 的一份错误答案，用来检验测试台：make ex-s2p DUT=bugs/s2p__wrap.sv
module s2p #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         bit_valid,
    input  logic         bit_in,
    output logic         word_valid,
    output logic [W-1:0] word
);
    localparam int CW = $clog2(W);
    logic [W-2:0]  sh;
    logic [CW-1:0] cnt;
    logic          last;
    assign last = bit_valid && (cnt == CW'(W - 1));

    always_ff @(posedge clk) begin
        if (rst)            cnt <= '0;
        else if (bit_valid) cnt <= cnt + 1'b1;
    end
    always_ff @(posedge clk) begin
        if (bit_valid) sh <= (W-1)'({sh, bit_in});
        if (last)      word <= {sh, bit_in};
    end
    always_ff @(posedge clk) begin
        if (rst) word_valid <= 1'b0;
        else     word_valid <= last;
    end
endmodule
