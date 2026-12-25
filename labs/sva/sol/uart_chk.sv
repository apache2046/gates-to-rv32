// 参考答案：串口发送器的一组断言，照着时间表一行一条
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

    // 肯收的时候，线一定是高的：不是空闲，就是停止位的最后一个周期
    a_idle:  assert property (ready |-> tx);

    // 起始位：正好占满 CPB 个周期
    a_start: assert property (valid && ready |=> !tx [*CPB]);

    // 停止位：前面有 1 个起始位、8 个数据位
    a_stop:  assert property (valid && ready |-> ##(9 * CPB + 1) tx [*CPB]);

    // 一帧 10 × CPB 个周期：前面一直不肯收，最后一个周期肯收
    a_len:   assert property (valid && ready |=> !ready [*(10 * CPB - 1)] ##1 ready);

    // 数据位：在每一位的正中间看一眼，和收下的那个周期的 data 对账
    for (genvar k = 0; k < 8; k++) begin : g_bit
        localparam int MID = (k + 1) * CPB + 1 + CPB / 2;
        a_data: assert property (valid && ready |-> ##MID tx == $past(data[k], MID));
    end
endmodule
