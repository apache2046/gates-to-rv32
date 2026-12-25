// ROM：内容在综合时就从文件里读进来，做成位流的一部分。同步读，才能放进块 RAM
module rom #(
    parameter     FILE = "rtl/rom.hex",         // 相对“运行工具的目录”，不是相对这个文件
    parameter int AW   = 8
) (
    input  logic          clk,
    input  logic [AW-1:0] addr,
    output logic [7:0]    data
);
    logic [7:0] mem [2**AW];

    initial $readmemh(FILE, mem);               // 设计里允许的 initial 只有这一类：给初值

    always_ff @(posedge clk) data <= mem[addr];
endmodule
