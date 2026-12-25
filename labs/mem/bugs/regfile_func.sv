// RV32 寄存器堆：两个读口的逻辑一样，写成一个函数，用两次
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

    function automatic logic [31:0] read(input logic [4:0] a);
        if (a == 5'd0)                       read = 32'd0;
        else if (BYPASS && we && a == waddr) read = wdata;
        else                                 read = regs[a];
    endfunction

    assign rdata1 = read(raddr1);
    assign rdata2 = read(raddr2);
endmodule
