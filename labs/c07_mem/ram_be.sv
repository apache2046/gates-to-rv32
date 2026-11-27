// 练习 7.1：带字节写使能的 RAM。每个单元 32 位（4 个字节），wstrb 的第 i 位为 1 才写第 i 个字节。
// 处理器的 sb（存字节）、sh（存半字）指令就靠它：只改一个字里的一部分。
// 现在的实现只要 wstrb 不全为 0 就整字写入，把它改对。
module ram_be #(
    parameter int  DEPTH = 16,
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
        if (wstrb != 4'b0000) mem[addr] <= wdata;       // TODO：按字节写
    end

    assign rdata = mem[addr];
endmodule
