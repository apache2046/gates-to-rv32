// 练习 sfifo 的一份错误答案，用来检验测试台：make ex-sfifo DUT=bugs/sfifo__count.sv
module sfifo #(
    parameter int W     = 8,
    parameter int DEPTH = 16
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         push,
    input  logic [W-1:0] wdata,
    output logic         full,
    input  logic         pop,
    output logic [W-1:0] rdata,
    output logic         empty
);
    localparam int AW = $clog2(DEPTH);
    logic [W-1:0]  mem [DEPTH];
    logic [AW-1:0] wp, rp;
    logic [AW:0]   n;
    assign empty = (n == 0);
    assign full  = (n == (AW+1)'(DEPTH));
    always_ff @(posedge clk) begin
        if (rst) begin
            wp <= '0;
            rp <= '0;
            n  <= '0;
        end else begin
            if (push && !full) begin
                mem[wp] <= wdata;
                wp <= wp + 1'b1;
            end
            if (pop && !empty) rp <= rp + 1'b1;
            if (push && !full)      n <= n + 1'b1;
            else if (pop && !empty) n <= n - 1'b1;
        end
    end
    assign rdata = mem[rp];
endmodule
