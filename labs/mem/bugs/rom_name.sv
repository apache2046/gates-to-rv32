// 只读存储器，内容从文件里装
module rom #(
    parameter  int WIDTH = 32,
    parameter  int DEPTH = 16,
    parameter      FILE  = "hello.hex",
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic [AW-1:0]    addr,
    output logic [WIDTH-1:0] data
);
    logic [WIDTH-1:0] mem [DEPTH];

    initial $readmemh("helo.hex", mem);

    assign data = mem[addr];
endmodule
