// 练习 regs31：make atpg-regs 证明了 293 个故障谁也测不出来，它们全在 x0 那 32 个触发器和它们的读出通路上。
// 功能不变，把这份浪费去掉，让测不出来的故障降到 5 类以内（剩下的一两类是综合器留下的，RTL 管不着）。
module regfile (
    input  logic        clk,
    input  logic        we,
    input  logic [4:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [4:0]  raddr1,
    output logic [31:0] rdata1,
    input  logic [4:0]  raddr2,
    output logic [31:0] rdata2
);
    logic [31:0] regs [32];

    always_ff @(posedge clk) begin
        if (we && waddr != 5'd0) regs[waddr] <= wdata;
    end

    assign rdata1 = (raddr1 == 5'd0) ? 32'd0 : regs[raddr1];
    assign rdata2 = (raddr2 == 5'd0) ? 32'd0 : regs[raddr2];
endmodule
