// 练习：给串口发送器写一组断言。只看端口：valid / ready / data 收下字节，tx 是串行线。
//
// 时间表（CPB = 每一位占几个时钟周期）。valid && ready 的那个周期叫第 0 个周期：
//   第 1 – CPB 个周期                 起始位，tx = 0
//   之后 8 × CPB 个周期               数据位，先发 data[0]，每一位占 CPB 个周期
//   再之后 CPB 个周期                 停止位，tx = 1
//   停止位的最后一个周期               ready 又变成 1，可以收下一个字节
//   空闲                              tx = 1，ready = 1
//
// 裁判有六个发送器：一个正确，五个各藏一个错。正确的不许误报，错的都要抓住。
module uart_chk #(
    parameter int CPB = 4
) (
    input logic       clk,
    input logic       rst,
    input logic       valid,
    input logic       ready,
    input logic [7:0] data,
    input logic       tx
);
    default clocking @(posedge clk); endclocking
    default disable iff (rst);

    // 示范一条：收下一个字节之后的下一个周期，ready 必须放下
    a_busy: assert property (valid && ready |=> !ready);

    // TODO：把时间表里的其余几行也写成断言

    logic unused;
    assign unused = &{1'b0, data, tx, CPB == 0};
endmodule
