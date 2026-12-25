// 工具：Icarus
// 现象：不认
// 说明：对子模块送出来的枚举信号调用 `.name()`：编译得过，运行时才说
// 改法：用一个函数把它翻成字符串；或者先存进一个变量
package p;
    typedef enum logic {IDLE, RUN} state_t;
endpackage
module sub (output p::state_t s);
    assign s = p::RUN;
endmodule
module t;
    p::state_t s;
    sub u (.s);
    initial #1 if (s.name() == "RUN") $display("PASS");
endmodule
