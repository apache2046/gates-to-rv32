// 练习：这份检查器在正确的设计上从来不报错，看上去一切都好。可是四条里有两条永远不可能报错。
// 找出是哪两条，改好它们。标签不要改。
//
// 接口是 valid / ready，外加一条这个接口特有的规矩：收下一个之后，valid 至少要空一个周期。
//   a_hold    没被收下，valid 不许放下
//   a_data    没被收下，data 不许变
//   a_gap     收下之后的那个周期，valid 必须为 0
//   a_limit   valid 举起来之后，最多再等 6 个周期就要被收下
module vacfix (
    input logic       clk,
    input logic       rst,
    input logic       valid,
    input logic       ready,
    input logic [7:0] data
);
    a_hold:  assert property (@(posedge clk) disable iff (rst)
        valid && !ready |=> valid);

    a_data:  assert property (@(posedge clk) disable iff (rst)
        valid && !ready && $rose(ready) |=> $stable(data));

    a_gap:   assert property (@(posedge clk) disable iff (!rst)
        valid && ready |=> !valid);

    a_limit: assert property (@(posedge clk) disable iff (rst)
        $rose(valid) |-> ##[0:6] ready);
endmodule
