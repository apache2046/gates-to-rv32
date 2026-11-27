// 同一个信号 y 被两条 assign 驱动，一条给 0，一条给 1。
// 编译时加 -DUSE_LOGIC，y 的类型就从 wire 换成 logic（make two-wire / make two-logic）。
module two_drivers;
    logic a = 1'b0, b = 1'b1;
`ifdef USE_LOGIC
    logic y;          // 变量：只允许一个驱动
`else
    wire  y;          // 线网：允许多个驱动
`endif
    assign y = a;
    assign y = b;

    initial #1 $display("a=%b  b=%b  →  y=%b", a, b, y);
endmodule
