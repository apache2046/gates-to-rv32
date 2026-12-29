// 三次比较，三选一：谁居中只有三种情形，恰好一种成立，所以三路各自与一下，再或起来。（审稿时提的。）
module med3 (
    input  logic [7:0] a, b, c,
    output logic [7:0] m
);
    logic ab, bc, ac, sa, sb;
    assign ab = a > b;
    assign bc = b > c;
    assign ac = a > c;
    assign sb = ~(ab ^ bc);
    assign sa = ab ^ ac;                    // sa 和 sb 不会同时是 1
    assign m  = ({8{sb}} & b) | ({8{~sb & ~sa}} & c) | ({8{sa}} & a);
endmodule
