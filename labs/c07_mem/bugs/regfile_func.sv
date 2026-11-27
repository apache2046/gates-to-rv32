// 一个只在仿真里出错的写法：函数体里读了“不是参数”的信号。
// assign 只在右边表达式里出现的信号变化时重算，这里右边只有 raddr1 / raddr2；
// regs、we、wdata 藏在函数体里，它们变了，仿真器不会重新调用函数。
// 综合出的电路是对的，仿真结果却是旧的：仿真与硬件不一致。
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

    function automatic logic [31:0] read(input logic [4:0] addr);
        if (addr == 5'd0)                         read = 32'd0;
        else if (BYPASS && we && addr == waddr)   read = wdata;
        else                                      read = regs[addr];
    endfunction

    assign rdata1 = read(raddr1);
    assign rdata2 = read(raddr2);
endmodule
