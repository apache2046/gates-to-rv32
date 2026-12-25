// 和 gray_cnt.sv 只差一处：从 gray 送出去的其实是二进制
module gray_cnt #(
    parameter int W = 4
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         inc,
    output logic [W-1:0] bin,
    output logic [W-1:0] gray
);
    logic [W-1:0] bin_next;
    assign bin_next = bin + W'(inc);

    always_ff @(posedge clk) begin
        if (rst) begin
            bin  <= '0;
            gray <= '0;
        end else begin
            bin  <= bin_next;
            gray <= bin_next;
        end
    end

`ifdef FORMAL
    logic past_valid = 1'b0;
    always_ff @(posedge clk) past_valid <= 1'b1;
    always @(posedge clk) if (!past_valid) assume (rst);

    always @(posedge clk) begin
        if (past_valid && !$past(rst) && !rst) begin
            a_onebit: assert ($countones(gray ^ $past(gray)) <= 1);
        end
    end
`endif
endmodule
