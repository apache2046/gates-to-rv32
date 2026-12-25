// 练习：带纠错码的 RAM，每个字存 39 位。整个字的读和写已经做好，缺的是“只写几个字节”。
//
//   req 和 ready 都是 1 的时钟沿，收下一次访问：
//     wstrb = 0000   读。下一个周期 rdata 有效，已经改正；bad 为 1 表示错了两位
//     wstrb = 1111   写整个字
//     其余           只写 wstrb 为 1 的那几个字节，别的字节不变
//   要求：
//     1. 只写几个字节时，紧接着的那个周期 ready 为 0，把合好的字写回去；其余时候 ready 都是 1
//     2. 单元里的旧字可能已经错了一位，写回去的必须是改正过的
module ram_ecc (
    input  logic        clk,
    input  logic        rst,
    input  logic        req,
    output logic        ready,
    input  logic [3:0]  wstrb,
    input  logic [7:0]  addr,
    input  logic [31:0] wdata,
    output logic [31:0] rdata,
    output logic        bad
);
    logic [38:0] mem [256];
    logic [38:0] code_in, code_out;             // 要写进 RAM 的 39 位；从 RAM 读出来的 39 位
    logic [31:0] word;                          // 要编码的 32 位
    logic [7:0]  a;
    logic        we, re, fixed;

    secded_enc enc (.d(word), .c(code_in));
    secded_dec dec (.c(code_out), .d(rdata), .fixed(fixed), .bad(bad));

    always_ff @(posedge clk) begin              // 一个周期只动一次 RAM：要么写，要么读
        if (we)      mem[a]   <= code_in;
        else if (re) code_out <= mem[a];
    end

    // 要改的在下面。现在只写一个字节时，整个字都被换掉了
    assign ready = 1'b1;
    assign a     = addr;
    assign we    = req && (wstrb != 4'b0000);
    assign re    = req && (wstrb == 4'b0000);
    assign word  = wdata;
endmodule
