// 参考答案：a_data 的前件自相矛盾，a_gap 的复位极性反了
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
        valid && !ready |=> $stable(data));

    a_gap:   assert property (@(posedge clk) disable iff (rst)
        valid && ready |=> !valid);

    a_limit: assert property (@(posedge clk) disable iff (rst)
        $rose(valid) |-> ##[0:6] ready);
endmodule
