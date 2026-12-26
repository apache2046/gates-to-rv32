// 铭牌：程序在这里问出自己跑在哪一种 G1 上。同一份程序要在两种芯片上都能跑，差别全写在这几个只读的字里。
//   0x00  ID        “G1F”或“G1C”加一个版本号
//   0x04  CLK_HZ    处理器的时钟，每秒几个周期。串口的分频系数、声音的周期都从它算
//   0x08  RAM_BYTES 0x8000_0000 起有多少内存
//   0x0c  STACK     开机时可以用作栈顶的地址
//   0x10  FEATURES  第 0 位：处理器有 CSR、中断和 cache（没有的话，程序不能碰 csrr、fence.i 这些指令）
//   0x14  TIME_HZ   mtime 每秒加几次
module g1_id #(
    parameter bit          CHIP      = 1'b1,
    parameter logic [31:0] CLK_HZ    = 32'd25_000_000,
    parameter logic [31:0] RAM_BYTES = 32'd8 * 32'd1024 * 32'd1024,
    parameter logic [31:0] STACK     = 32'h4000_1000,
    parameter logic [31:0] TIME_HZ   = 32'd12_500_000
) (
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr
);
    assign pready  = 1'b1;
    assign pslverr = pwrite;                 // 只读
    always_comb begin
        case (paddr[4:2])
            3'd0:    prdata = {8'h01, CHIP ? "C" : "F", "1", "G"};           // 按字节读，依次是 G、1、C 或 F、版本号
            3'd1:    prdata = CLK_HZ;
            3'd2:    prdata = RAM_BYTES;
            3'd3:    prdata = STACK;
            3'd4:    prdata = {31'd0, CHIP};
            3'd5:    prdata = TIME_HZ;
            default: prdata = 32'd0;
        endcase
    end
    logic unused;
    assign unused = &{1'b0, psel, penable, paddr[31:5], paddr[1:0]};
endmodule
