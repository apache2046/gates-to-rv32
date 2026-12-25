// 寄存器堆：32 个 32 位寄存器，两个读口（组合逻辑）、一个写口。
// 同一个周期里正在写的寄存器，读到的是新值：W 段写、D 段读时不用再等一个周期。
module regfile (
    input  logic        clk,
    input  logic        we,             // 写 x0 的指令在译码时就去掉了 we，这里不用再判断
    input  logic [4:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [4:0]  raddr1,
    output logic [31:0] rdata1,
    input  logic [4:0]  raddr2,
    output logic [31:0] rdata2
);
    logic [31:0] regs [32];

    always_ff @(posedge clk) if (we) regs[waddr] <= wdata;

    assign rdata1 = (raddr1 == 5'd0) ? 32'd0 : (we && waddr == raddr1) ? wdata : regs[raddr1];
    assign rdata2 = (raddr2 == 5'd0) ? 32'd0 : (we && waddr == raddr2) ? wdata : regs[raddr2];
endmodule
