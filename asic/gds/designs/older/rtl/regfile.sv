// RV32 寄存器堆：32 个 32 位寄存器，两个读口、一个写口。
//   · x0 恒为 0：写它无效，读它永远得到 0
//   · 读是组合的：给出编号，当拍就得到值
//   · BYPASS = 1 时，同一拍里“正在写的寄存器”被读到的是新值（流水线里要用，第 13 章）
module regfile #(
    parameter bit BYPASS = 1'b0
) (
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

    // 读口：x0 读出 0；带旁路且正好在写这个寄存器时读出新值；否则读存储的值
    assign rdata1 = (raddr1 == 5'd0)                 ? 32'd0 :
                    (BYPASS && we && raddr1 == waddr) ? wdata : regs[raddr1];
    assign rdata2 = (raddr2 == 5'd0)                 ? 32'd0 :
                    (BYPASS && we && raddr2 == waddr) ? wdata : regs[raddr2];
endmodule
