// 证明时用来顶替 rtl/dbg_sync2.sv 的模型。证明工具把时间切成一小步一小步，clk 可以在任何一步变。
// d 要是在时钟沿的前一步刚刚变过，第一级采到旧值还是新值都有可能：coin 由求解器自己挑，专挑能出错的那一种。
module dbg_sync2 (
    input  logic clk,
    input  logic d,
    output logic q
);
    (* gclk *)   logic gclk;                // 每一小步走一次的时钟，只有证明工具认识
    (* anyseq *) logic coin;                // 每一小步都可以是任意值
    logic d_q, m;

    always @(posedge gclk) d_q <= d;        // d 在前一步的值

    always_ff @(posedge clk) begin
        m <= coin ? d_q : d;
        q <= m;
    end
endmodule
