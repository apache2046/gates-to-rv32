// 纠错码的证明：数据任意，坏在哪里也任意。电路是组合逻辑，只有一个时刻，一步就证完所有情形
module secded_fv (
    input logic [31:0] d,
    input logic [5:0]  i, j             // 坏的是哪两位
);
    logic [38:0] c, one;
    logic [31:0] q0, q1, q2;
    logic        fixed0, fixed1, fixed2, bad0, bad1, bad2;

    assign one = 39'd1;
    secded_enc enc  (.d(d), .c(c));
    secded_dec none (.c(c),                           .d(q0), .fixed(fixed0), .bad(bad0));
    secded_dec once (.c(c ^ (one << i)),              .d(q1), .fixed(fixed1), .bad(bad1));
    secded_dec both (.c(c ^ (one << i) ^ (one << j)), .d(q2), .fixed(fixed2), .bad(bad2));

    always_comb begin
        assume (i < 39 && j < 39 && i != j);
        a_none:  assert (q0 == d && !fixed0 && !bad0);
        a_one:   assert (q1 == d && fixed1 && !bad1);
        a_two:   assert (bad2 && !fixed2);
        c_two:   cover (bad2 && q2 != d);
    end
endmodule
