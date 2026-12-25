// 打印“式子、它的值、为什么”三栏，用制表符隔开。`"e`" 把宏的参数原样变成字符串，所以左边印的就是代码本身
`define SHOWB(e, why) $display("%s\t%b\t%s", `"e`", e, why);
`define SHOWD(e, why) $display("%s\t%0d\t%s", `"e`", e, why);
`define SHOWH(e, why) $display("%s\t%h\t%s", `"e`", e, why);
`define HEAD(t) $display("#%s", t);
