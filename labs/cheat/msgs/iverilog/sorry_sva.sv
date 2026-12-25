// 找：Error in property_spec
// 意思：它不会并发断言。没有 `->`、`##` 的那几种说 `sorry: concurrent_assertion_item not supported`，其余的直接是语法错误
// 办法：改用寄存器加立即断言，见[[cheat_verif#recipes|断言菜谱]]；或者用 `ifndef __ICARUS__` 把它们包起来
module t (input logic clk, req, ack);
    assert property (@(posedge clk) req |=> ack);
endmodule
