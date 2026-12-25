// 端口个数可配的寄存器堆：NR 个读口、NW 个写口
module rf_ports #(
    parameter int NR = 2,
    parameter int NW = 1
) (
    input  logic             clk,
    input  logic [NW-1:0]    we,
    input  logic [5*NW-1:0]  waddr,
    input  logic [32*NW-1:0] wdata,
    input  logic [5*NR-1:0]  raddr,
    output logic [32*NR-1:0] rdata
);
    logic [31:0] regs [32];

    always_ff @(posedge clk) begin
        for (int w = NW - 1; w >= 0; w--) begin
            if (we[w] && waddr[5*w +: 5] != 5'd0)
                regs[waddr[5*w +: 5]] <= wdata[32*w +: 32];
        end
    end

    for (genvar r = 0; r < NR; r++) begin : g_read
        assign rdata[32*r +: 32] = (raddr[5*r +: 5] == 5'd0) ? 32'd0 : regs[raddr[5*r +: 5]];
    end
endmodule
