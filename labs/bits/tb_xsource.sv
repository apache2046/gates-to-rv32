// x 从哪里来：五种最常见的来源，各做一个最小的例子
`timescale 1ns/1ps
module plus1 (input logic [3:0] d, output logic [3:0] y);
    assign y = d + 4'd1;
endmodule

module tb_xsource;
    logic       clk = 0, sel;
    logic [3:0] cnt;                                // 一、触发器，从来没有复位
    always_ff @(posedge clk) cnt <= cnt + 4'd1;

    logic [3:0] y_open;                             // 二、例化时漏接了一根输入
    plus1 u_open (.d(), .y(y_open));

    wire  [3:0] bus;                                // 三、两个驱动者，意见不一
    assign bus = 4'b0011;
    assign bus = 4'b0101;

    logic [3:0] y_sel;                              // 四、选择端自己就是 x
    assign y_sel = sel ? 4'b0011 : 4'b0101;

    logic [3:0] v = 4'b1010, i = 4'd9;              // 五、下标越界
    logic       y_idx;
    assign y_idx = v[i];

    initial begin
        repeat (3) begin #5 clk = 1; #5 clk = 0; end
        $display("1 触发器没有复位，已经过了 3 个时钟沿   cnt    = %b", cnt);
        $display("2 例化时漏接了输入                      y_open = %b", y_open);
        $display("3 两个驱动者，0011 和 0101              bus    = %b", bus);
        $display("4 选择端是 x，两路是 0011 和 0101       y_sel  = %b", y_sel);
        $display("5 下标 9 超出了 v[3:0]                  y_idx  = %b", y_idx);
        if (cnt !== 4'bxxxx || y_open !== 4'bxxxx || bus !== 4'b0xx1 || y_sel !== 4'b0xx1 || y_idx !== 1'bx) begin
            $display("FAIL  xsource：有一处和预期不同");
            $fatal(1);
        end
        $display("PASS  xsource");
        $finish;
    end
endmodule
