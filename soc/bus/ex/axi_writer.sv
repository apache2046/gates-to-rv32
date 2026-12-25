// 练习：axi_reader 的另一半，只会写的 AXI4 主设备。
// 一次 burst 最多 MAXB 拍，不跨 4 KB 边界。一次只做一个 burst 就行：送出去 → 等到响应 → 下一个。
// 地址和数据各送各的：不许等 awready 来了才举 wvalid。有的从设备两样都看到了才收地址，那样两边就都等下去了。
module axi_writer #(
    parameter int MAXB = 16
) (
    input  logic        clk,
    input  logic        rst,
    // 命令：把后面从数据口来的 words 个字，写到 addr 开始的地方
    input  logic        start,
    input  logic [31:0] addr,          // 按字对齐
    input  logic [15:0] words,         // 至少 1
    output logic        busy,          // 直到最后一个写响应回来才放下
    output logic        error,         // 这条命令里有一次响应报过错
    // 数据从这里来
    input  logic        valid,
    output logic        ready,
    input  logic [31:0] data,
    // 写地址
    output logic        awvalid,
    input  logic        awready,
    output logic [31:0] awaddr,
    output logic [7:0]  awlen,
    output logic [2:0]  awsize,
    output logic [1:0]  awburst,
    // 写数据
    output logic        wvalid,
    input  logic        wready,
    output logic [31:0] wdata,
    output logic [3:0]  wstrb,
    output logic        wlast,
    // 写响应
    input  logic        bvalid,
    output logic        bready,
    input  logic [1:0]  bresp
);
    // 建议的状态：IDLE → PLAN（算好这一次的地址和拍数，存下来）→ SEND（地址和数据同时举出去，等到 B）→ 还有剩的就回到 PLAN
    // 这一次取几拍，和 axi_reader.sv 里的算法一样
    assign busy    = 1'b0;
    assign error   = 1'b0;
    assign ready   = 1'b0;
    assign awvalid = 1'b0;
    assign awaddr  = 32'd0;
    assign awlen   = 8'd0;
    assign awsize  = 3'b010;
    assign awburst = 2'b01;
    assign wvalid  = 1'b0;
    assign wdata   = data;
    assign wstrb   = 4'hf;
    assign wlast   = 1'b0;
    assign bready  = 1'b0;

    logic unused;
    assign unused = &{1'b0, clk, rst, start, addr, words, valid, awready, wready, bvalid, bresp, MAXB[0]};
endmodule
