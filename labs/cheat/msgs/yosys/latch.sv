// 找：Latch inferred for signal
// 意思：组合逻辑漏了一条路
// 办法：`always_comb` 开头先给默认值
module t (input logic en, d, output logic q);
    always_comb if (en) q = d;
endmodule
