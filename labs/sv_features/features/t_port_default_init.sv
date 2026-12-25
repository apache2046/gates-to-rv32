// @title 端口有默认值，外面的变量又在声明处给了初值
module addk (input logic [7:0] a, input logic [7:0] k = 8'd3, output logic [7:0] y);
    assign y = a + k;
endmodule

module tb;
    `include "check.svh"
    logic [7:0] a = 8'd10;
    logic [7:0] k = 8'd100;
    logic [7:0] y;
    addk u (.a(a), .k(k), .y(y));
    initial begin
        #1 `CHECK(k, 8'd100)                         // 子模块的默认值不该动到外面的 k
        `CHECK(y, 8'd110)
        `DONE
    end
endmodule
