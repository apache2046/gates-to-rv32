// RV32 寄存器堆，带可选的旁路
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

    assign rdata1 = (BYPASS && we && raddr1 == waddr) ? wdata :
                    (raddr1 == 5'd0)                  ? 32'd0 : regs[raddr1];
    assign rdata2 = (BYPASS && we && raddr2 == waddr) ? wdata :
                    (raddr2 == 5'd0)                  ? 32'd0 : regs[raddr2];
endmodule
