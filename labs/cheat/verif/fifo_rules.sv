// 挂在 fifo 里面的规矩。bind 之后它就像写在 fifo 里一样，看得见内部信号，而设计文件一个字也不用改
module fifo_rules #(
    parameter int AW    = 4,
    parameter int DEPTH = 16
) (
    input logic        clk,
    input logic        rst,
    input logic        in_valid,
    input logic        in_ready,
    input logic        out_valid,
    input logic        out_ready,
    input logic [AW:0] level
);
    default clocking @(posedge clk); endclocking
    default disable iff (rst);

    a_depth: assert property (level <= DEPTH)
             else $error("存了 %0d 个，超过深度", $sampled(level));
    a_wait:  assert property (out_valid && !out_ready |=> out_valid)
             else $error("还没被取走，out_valid 就放下了");
    c_full:  cover property (level == DEPTH ##1 level < DEPTH);
endmodule

bind fifo fifo_rules #(.AW(AW), .DEPTH(DEPTH)) u_rules (.*);        // 每一个 fifo 实例里都放一份
