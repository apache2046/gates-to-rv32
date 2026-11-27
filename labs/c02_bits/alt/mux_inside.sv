// 芯片内部“几个数据源轮流用一根线”的正确写法：选择器。任何时刻都恰好有一个驱动源。
module tri_inside (
    input  logic a,
    input  logic b,
    input  logic sel,           // 0：选 a；1：选 b
    output logic y
);
    assign y = sel ? b : a;
endmodule
