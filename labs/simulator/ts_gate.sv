// 延迟 2 个时间单位的反相器。这个文件没有写 `timescale，“单位”是多长，它自己不知道
module ts_gate (
    input  logic a,
    output logic y
);
    assign #2 y = ~a;
endmodule
