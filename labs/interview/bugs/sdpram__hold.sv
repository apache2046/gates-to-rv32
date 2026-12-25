// 练习 sdpram 的一份错误答案，用来检验测试台：make ex-sdpram DUT=bugs/sdpram__hold.sv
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
    logic [W-1:0] ram_q, new_q;
    logic         hit_q;
    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
        if (re) ram_q <= mem[raddr];
        hit_q <= we && (waddr == raddr);
        new_q <= wdata;
    end
    assign rdata = hit_q ? new_q : ram_q;
endmodule
