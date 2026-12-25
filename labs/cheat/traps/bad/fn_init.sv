// 工具：Icarus
// 现象：崩溃
// 说明：函数里声明局部变量时就给初值，结果又用函数名送回去
// 改法：声明和赋值分成两行
module t;
    function automatic int twice(input int a);
        int r = a + a;
        twice = r;
    endfunction
    initial if (twice(3) == 6) $display("PASS");
endmodule
