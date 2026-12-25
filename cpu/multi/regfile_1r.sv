// 只有一个读口的寄存器堆，同步读：这个沿给出编号，沿之后得到内容。
// 32 × 32 位、一读一写、同步读，正好放进 FPGA 的块 RAM，一个触发器都不用
module regfile_1r #(
    parameter bit BYPASS = 1'b0          // 1：同一个沿上又写又读同一个寄存器时，读到新值
) (
    input  logic        clk,
    input  logic        we,
    input  logic [4:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [4:0]  raddr,
    output logic [31:0] rdata
);
    logic [31:0] regs [32];
    logic [31:0] q;
    logic        zero;                   // 上一个沿读的是 x0

    always_ff @(posedge clk) begin
        if (we) regs[waddr] <= wdata;    // x0 也可以写进去，反正读的时候不看它
        q    <= (BYPASS && we && waddr == raddr) ? wdata : regs[raddr];
        zero <= (raddr == 5'd0);
    end
    assign rdata = zero ? 32'd0 : q;
endmodule
