// 只读存储器：内容在仿真开始（或 FPGA 配置）时从十六进制文本文件装入
module rom #(
    parameter int    WIDTH = 32,
    parameter int    DEPTH = 16,
    parameter string FILE  = "hello.hex",
    localparam int   AW    = $clog2(DEPTH)
) (
    input  logic [AW-1:0]    addr,
    output logic [WIDTH-1:0] data
);
    logic [WIDTH-1:0] mem [DEPTH];

    initial $readmemh(FILE, mem);       // 每行一个十六进制数，依次放进 mem[0]、mem[1] ……

    assign data = mem[addr];
endmodule
