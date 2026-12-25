// 用并发断言写 valid / ready 的两条规矩，外加一条覆盖。只有 Verilator 跑得动。
module hs_sva (
    input logic       clk,
    input logic       rst,
    input logic       valid,
    input logic       ready,
    input logic [7:0] data
);
    // 举起来就不许放下：这个周期没被收下，下个周期 valid 必须还在
    p_hold: assert property (@(posedge clk) disable iff (rst)
        valid && !ready |=> valid);

    // 等待期间数据不许变
    p_data: assert property (@(posedge clk) disable iff (rst)
        valid && !ready |=> $stable(data));

    // 不是规矩，是提问：“等过一个周期才被收下”出现过几次？
    int n_wait = 0;
    c_wait: cover property (@(posedge clk) disable iff (rst)
        valid && !ready ##1 valid && ready) n_wait++;

    final $display("c_wait：等过才被收下的有 %0d 次", n_wait);
endmodule
