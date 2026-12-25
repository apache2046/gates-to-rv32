// 练习：把三条规矩翻译成断言。对象是一个多周期运算部件，start 启动，busy 表示正在算，done 表示这个周期结果出来了。
//
//   a_pulse   done 每次只亮一个周期：这个周期亮了，下个周期必须灭
//   a_nostart busy 为 1 的时候不许再给 start
//   a_limit   start 之后最多 8 个周期，done 必须亮（紧跟着的下一个周期算第 1 个）
//
// 下面三条现在什么都没有查（条件恒为真）。标签不要改，裁判靠它认出是哪一条在报错。
module rules3 (
    input logic clk,
    input logic rst,
    input logic start,
    input logic busy,
    input logic done
);
    default clocking @(posedge clk); endclocking
    default disable iff (rst);

    a_pulse:   assert property (1'b1);        // TODO
    a_nostart: assert property (1'b1);        // TODO
    a_limit:   assert property (1'b1);        // TODO

    // 这几个信号你不一定都用得上；这一行只是免得工具抱怨有输入没接
    logic unused;
    assign unused = &{1'b0, start, busy, done};
endmodule
