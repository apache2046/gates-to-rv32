// 练习：带字节写使能的 RAM。每个单元 32 位，也就是 4 个字节；wstrb 的第 i 位为 1，才写第 i 个字节。
// 处理器的 sb（存一个字节）、sh（存半字）指令就靠它：只改一个字里的一部分，其余字节保持原样。
// 现在的写法只要 wstrb 不全为 0 就把整个字都写掉，把它改对。
module ram_be #(
    parameter  int DEPTH = 256,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic          clk,
    input  logic [3:0]    wstrb,
    input  logic [AW-1:0] addr,
    input  logic [31:0]   wdata,
    output logic [31:0]   rdata
);
    logic [31:0] mem [DEPTH];

    always_ff @(posedge clk) begin
        if (wstrb != 4'b0000) mem[addr] <= wdata;        // 要改：一个字节一个字节地决定写不写
        else                  rdata     <= mem[addr];
    end
endmodule
