// 端口个数可配的寄存器堆：NR 个读口、NW 个写口，用来量“多一个端口要多少电路”。
// 各口的信号首尾相接拼成一根宽总线：第 k 个口的地址是 raddr[5*k +: 5]。
// 两个写口在同一个沿写同一个寄存器时，编号大的写口赢。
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
        for (int w = 0; w < NW; w++) begin
            if (we[w] && waddr[5*w +: 5] != 5'd0)
                regs[waddr[5*w +: 5]] <= wdata[32*w +: 32];
        end
    end

    for (genvar r = 0; r < NR; r++) begin : g_read
        assign rdata[32*r +: 32] = (raddr[5*r +: 5] == 5'd0) ? 32'd0 : regs[raddr[5*r +: 5]];
    end
endmodule
