// 读口、写口个数可以选的寄存器堆：32 个 32 位寄存器。用来量“多一个口要多少面积”。
// 两个写口同一拍写同一个寄存器时，编号大的写口算数。
module rf_ports #(
    parameter int R = 2,                // 读口
    parameter int W = 1                 // 写口
) (
    input  logic               clk,
    input  logic [W-1:0]       we,
    input  logic [W-1:0][4:0]  waddr,
    input  logic [W-1:0][31:0] wdata,
    input  logic [R-1:0][4:0]  raddr,
    output logic [R-1:0][31:0] rdata
);
    logic [31:0] regs [32];

    always_ff @(posedge clk)
        for (int w = 0; w < W; w++)
            if (we[w]) regs[waddr[w]] <= wdata[w];

    for (genvar r = 0; r < R; r++) begin : g_read
        assign rdata[r] = regs[raddr[r]];
    end
endmodule
