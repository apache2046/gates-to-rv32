// 练习 arb：N 个请求抢一个资源
//   req[i] = 1 表示第 i 家要用；grant 是独热码，告诉大家这个周期给了谁，没有人请求时全 0。
//   ready = 1 的那个时钟沿，这一次授权被用掉（和 valid / ready 握手一样）。
//   1. RR = 0，固定优先级：编号小的优先。
//   2. RR = 1，round-robin：从“上次用掉授权的那一家”的下一家开始找，绕一圈。复位后从 0 号开始找。
//   3. 授权发出去、还没有被用掉（ready = 0），就不许换人，哪怕来了优先级更高的。
//      测试台保证：请求一旦拉高，在被用掉之前不会撤。
//   grant 是组合输出：请求来的那个周期就要给出来。
module arb #(
    parameter int N  = 4,
    parameter bit RR = 1'b1
) (
    input  logic         clk,
    input  logic         rst,
    input  logic [N-1:0] req,
    input  logic         ready,
    output logic [N-1:0] grant
);
    // 删掉下面几行，写你自己的
    assign grant = '0;

    logic unused;
    assign unused = &{clk, rst, req, ready, RR};
endmodule
