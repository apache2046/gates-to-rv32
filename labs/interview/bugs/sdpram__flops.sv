// 练习 sdpram 的一份错误答案，用来检验测试台：make ex-sdpram DUT=bugs/sdpram__flops.sv
module sdpram #(
    parameter int W = 8,
    parameter int D = 256
) (
    input  logic                 clk,
    input  logic                 we,
    input  logic [$clog2(D)-1:0] waddr,
    input  logic [W-1:0]         wdata,
    input  logic                 re,
    input  logic [$clog2(D)-1:0] raddr,
    output logic [W-1:0]         rdata
);
    logic [W-1:0] mem [D];
    logic [W-1:0] now;
    assign now = (we && waddr == raddr) ? wdata : mem[raddr];
    always_ff @(posedge clk) begin
        for (int i = 0; i < D; i++)
            if (we && int'(waddr) == i) mem[i] <= wdata;
        if (re) rdata <= now;
    end
endmodule
