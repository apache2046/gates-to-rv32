// 测试台用的 APB 主设备：代替桥，给单个外设出题。
//   wr(地址, 数据)、rd(地址, 数据)：整字；wr8、rd8：一个字节，放在它该在的那一段上
//   gap：两次传输之间最多空几个周期（随机），0 = 一次接一次
// psel 只有一根。没有传输的时候，地址和数据线上故意放 x：谁偷看谁出错
`timescale 1ns/1ps
module apb_master (
    input  logic        clk,
    input  logic        rst,
    output logic        psel,
    output logic        penable,
    output logic        pwrite,
    output logic [31:0] paddr,
    output logic [31:0] pwdata,
    output logic [3:0]  pstrb,
    input  logic [31:0] prdata,
    input  logic        pready,
    input  logic        pslverr
);
    int   gap = 0, seed = 1, count = 0;
    logic failed = 1'b0;                              // 上一次传输，外设回答了出错
    initial {psel, penable} = 2'b00;

    task automatic transfer(input logic [31:0] a, input logic w, input logic [31:0] d, input logic [3:0] s, output logic [31:0] got);
        if (clk) @(negedge clk);
        if (gap > 0) repeat (int'($unsigned($random(seed)) % (gap + 1))) @(negedge clk);
        psel = 1'b1; penable = 1'b0; pwrite = w; paddr = a; pwdata = w ? d : 'x; pstrb = s;
        @(negedge clk) penable = 1'b1;
        do @(posedge clk); while (pready !== 1'b1);
        got    = prdata;
        failed = pslverr;
        @(negedge clk);
        psel = 1'b0; penable = 1'b0; pwrite = 1'bx; paddr = 'x; pwdata = 'x; pstrb = 'x;
        count++;
    endtask

    logic [31:0] junk;
    task automatic wr(input logic [31:0] a, input logic [31:0] d);
        transfer(a, 1'b1, d, 4'hf, junk);
    endtask
    task automatic rd(input logic [31:0] a, output logic [31:0] d);
        transfer(a, 1'b0, 32'd0, 4'h0, d);
    endtask
    task automatic wr8(input logic [31:0] a, input logic [7:0] d);
        transfer(a, 1'b1, {24'd0, d} << (8 * a[1:0]), 4'b0001 << a[1:0], junk);
    endtask
    task automatic rd8(input logic [31:0] a, output logic [7:0] d);
        logic [31:0] w;
        transfer(a, 1'b0, 32'd0, 4'h0, w);
        d = w[8*a[1:0] +: 8];
    endtask

    logic unused;
    assign unused = rst;
endmodule
