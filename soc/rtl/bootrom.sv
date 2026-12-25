// 启动 ROM，0x0000_1000，4 KiB，只读。处理器复位后从这里开始（RESET_PC = 32'h1000），内容由 sw/boot/ 编译出来。
// 存储器是同步读的，能放进块 RAM。APB 的 SETUP 周期正好用来读它，所以 ACCESS 一个周期就够，不用等。
module bootrom #(
    parameter INIT = ""                    // $readmemh，每行一个字；空 = 不装，读出来全是 0
) (
    input  logic        clk,
    input  logic        rst,
    // APB
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr
);
    logic [31:0] mem [0:1023];
    // 要么装文件，要么清零，不能先清零再装：Yosys 0.71 不管先后，总是让赋值压过 $readmemh，装进去的就全是零
    initial
        if (INIT != "") $readmemh(INIT, mem);
        else for (int i = 0; i < 1024; i++) mem[i] = 32'd0;
    always_ff @(posedge clk) if (psel && !penable) prdata <= mem[paddr[11:2]];
    assign pready  = 1'b1;
    assign pslverr = pwrite;               // 只读：写它就报错

    logic unused;
    assign unused = &{1'b0, rst, paddr[31:12], paddr[1:0], pwdata, pstrb};
endmodule
