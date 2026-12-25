// 练习 segb：七段数码管右上角的 b 段。输入是一个 0 – 9 的数字，d3 是最高位
// 显示 5 和 6 时 b 段是灭的，其余八个数字都亮；10 – 15 不会出现。
// 用卡诺图化简。不算非门，最多只许用 4 个二输入的门
module segb (
    input  logic d3,
    input  logic d2,
    input  logic d1,
    input  logic d0,
    output logic y
);
    // 下面是照真值表抄的前三行（0、1、2），还没抄完，照这样抄下去门也会太多
    assign y = (~d3 & ~d2 & ~d1 & ~d0)
             | (~d3 & ~d2 & ~d1 &  d0)
             | (~d3 & ~d2 &  d1 & ~d0);
endmodule
