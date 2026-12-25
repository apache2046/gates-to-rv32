// 参考答案：把三条规矩翻译成断言
module rules3 (
    input logic clk,
    input logic rst,
    input logic start,
    input logic busy,
    input logic done
);
    default clocking @(posedge clk); endclocking
    default disable iff (rst);

    a_pulse:   assert property (done |=> !done);
    a_nostart: assert property (!(busy && start));
    a_limit:   assert property (start |-> ##[1:8] done);
endmodule
