// 用并发断言写 valid / ready 握手里“发送方必须遵守”的两条规矩（第 7 章），外加一条覆盖。
// 只看端口，哪个发送方都能挂上去查。Verilator 和商业仿真器支持；Icarus Verilog 不支持。
module hs_props (
    input logic       clk,
    input logic       rst,
    input logic       valid,
    input logic       ready,
    input logic [7:0] data
);
    // valid 举起来、对方还没收：下一拍 valid 必须还举着
    p_hold: assert property (@(posedge clk) disable iff (rst)
        valid && !ready |=> valid);

    // 等待期间数据不许变
    p_data: assert property (@(posedge clk) disable iff (rst)
        valid && !ready |=> $stable(data));

    // valid 刚举起的那一拍，上一拍一定是“没举着”或者“刚被收下”：这条恒成立，只为演示 $rose 和 $past
    p_rose: assert property (@(posedge clk) disable iff (rst)
        $rose(valid) |-> !$past(valid));

    // 覆盖：测试里有没有出现过“等了至少一拍才被收下”的情形
    c_wait: cover property (@(posedge clk) disable iff (rst)
        valid && !ready ##1 valid && ready);
endmodule
