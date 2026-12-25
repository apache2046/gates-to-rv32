// 参考答案：四选一仲裁器的检查器
module arb_chk (
    input logic       clk,
    input logic       rst,
    input logic [3:0] req,
    input logic [3:0] gnt
);
    default clocking @(posedge clk); endclocking
    default disable iff (rst);

    a_one:  assert property ($onehot0(gnt));                    // 最多一个
    a_req:  assert property ((gnt & ~req) == 4'd0);             // 只给提了请求的
    a_work: assert property (req != 4'd0 |-> gnt != 4'd0);      // 有人请求就不许空转

    // 从请求的这个周期起，4 个周期之内：要么轮到了，要么自己撤回了
    for (genvar i = 0; i < 4; i++) begin : g_dev
        a_turn: assert property (req[i] |-> ##[0:3] (gnt[i] || !req[i]));
    end
endmodule
