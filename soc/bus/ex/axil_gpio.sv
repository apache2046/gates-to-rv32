// 练习：接在 AXI4-Lite 上的 GPIO。寄存器：
//   0x0  OUT     读写：32 根输出引脚，按 wstrb 逐字节写
//   0x4  IN      只读：32 根输入引脚现在的样子（写它没有作用，响应照样是 OKAY）
//   0x8  TOGGLE  只写：写进来是 1 的那些位，把 OUT 对应的位翻过来（按 wstrb，没选中的字节不动）；读它得 0
//   别的地址     响应 SLVERR（10），什么也不做
// 端口都有了，握手和寄存器由你来写。现在它什么都不收，测试台会一直等到超时。
module axil_gpio (
    input  logic        clk,
    input  logic        rst,
    input  logic        awvalid,
    output logic        awready,
    input  logic [31:0] awaddr,
    input  logic        wvalid,
    output logic        wready,
    input  logic [31:0] wdata,
    input  logic [3:0]  wstrb,
    output logic        bvalid,
    input  logic        bready,
    output logic [1:0]  bresp,
    input  logic        arvalid,
    output logic        arready,
    input  logic [31:0] araddr,
    output logic        rvalid,
    input  logic        rready,
    output logic [31:0] rdata,
    output logic [1:0]  rresp,
    input  logic [31:0] pins_in,
    output logic [31:0] pins_out
);
    // ① 写：地址和数据谁先到都行。各准备一个格子
    // ② 两个格子都满了，而且上一个 B 已经被取走，才真的写，同时举起 bvalid
    // ③ 读：收下地址的那个周期就把数据寄存下来，举着它直到被取走
    assign awready = 1'b0;
    assign wready  = 1'b0;
    assign bvalid  = 1'b0;
    assign bresp   = 2'b00;
    assign arready = 1'b0;
    assign rvalid  = 1'b0;
    assign rdata   = 32'd0;
    assign rresp   = 2'b00;
    assign pins_out = 32'd0;

    logic unused;
    assign unused = &{1'b0, clk, rst, awvalid, awaddr, wvalid, wdata, wstrb, bready, arvalid, araddr, rready, pins_in};
endmodule
