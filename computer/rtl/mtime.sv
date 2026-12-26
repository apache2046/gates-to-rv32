// 时钟：CLINT（soc/rtl/clint.sv）里只留下 mtime。变体 F 的处理器没有中断，比较器和软件中断没有用处，省下两百个逻辑单元。
//   0xbff8  mtime 的低 32 位       0xbffc  高 16 位（12.5 MHz 走满 48 位要 260 天）。只读
module mtime (
    input  logic        clk,
    input  logic        rst,
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr
);
    logic [47:0] now;
    always_ff @(posedge clk) now <= rst ? 48'd0 : now + 48'd1;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign prdata  = !paddr[15] ? 32'd0 : paddr[2] ? {16'd0, now[47:32]} : now[31:0];

    logic unused;
    assign unused = &{1'b0, psel, penable, pwrite, paddr[31:16], paddr[14:3], paddr[1:0]};
endmodule
