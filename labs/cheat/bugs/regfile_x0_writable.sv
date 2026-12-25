// 故意写错的一份，用来检验测试台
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

    always_ff @(posedge clk)
        if (we) regs[waddr] <= wdata;

    assign rdata1 = regs[raddr1];     // 地址一变，数据当拍就变
    assign rdata2 = regs[raddr2];
endmodule
