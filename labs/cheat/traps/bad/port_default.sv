// 工具：Verilator
// 现象：算错
// 说明：端口的默认值盖掉外面的初值：端口写了默认值，外面的变量又在声明时给了初值
// 改法：初值在 `initial` 里赋，或者端口不写默认值
module sub (input int k = 3, output int y);
    assign y = k;
endmodule
module t;
    int k = 100, y;
    sub u (.k(k), .y(y));
    initial #1 if (y == 100) $display("PASS"); else $display("FAIL");
endmodule
