// 练习：给一个四选一的仲裁器写检查器。
//
//   req[i] 第 i 个设备在请求        gnt[i] 这个周期授权给第 i 个设备（和 req 同一个周期给出）
//
// 要保证的事（自己给断言起名字）：
//   1. 同一个周期最多授权给一个设备
//   2. 不许授权给没有请求的设备
//   3. 只要有人请求，这个周期就必须授权给其中一个，不许空转
//   4. 不许饿死：一个设备一直请求，那么从它开始请求的那个周期算起，4 个周期之内必须轮到它
//      （中途自己撤回请求的不算）
//
// 可以用并发断言，也可以用寄存器加立即断言。四个设备的第 4 条写法一样，用 for 循环生成。
module arb_chk (
    input logic       clk,
    input logic       rst,
    input logic [3:0] req,
    input logic [3:0] gnt
);
    default clocking @(posedge clk); endclocking
    default disable iff (rst);

    // TODO

    logic unused;
    assign unused = &{1'b0, req, gnt};
endmodule
