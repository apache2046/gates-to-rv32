// 只读存储器：没有写口，内容在一开始从一个十六进制文本文件里装进来
module rom #(
    parameter  int WIDTH = 32,
    parameter  int DEPTH = 16,
    parameter      FILE  = "hello.hex",          // 不写类型：Yosys 自带的读入器不认 parameter string
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic [AW-1:0]    addr,
    output logic [WIDTH-1:0] data
);
    logic [WIDTH-1:0] mem [DEPTH];

    initial $readmemh(FILE, mem);                // 文件里的数依次放进 mem[0]、mem[1] ……

    assign data = mem[addr];
endmodule
