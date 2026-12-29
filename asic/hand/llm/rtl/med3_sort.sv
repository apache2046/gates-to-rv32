// 先把 a、b 排好，再拿 c 去夹：max(min(a, b), min(max(a, b), c))。
module med3 (
    input  logic [7:0] a, b, c,
    output logic [7:0] m
);
    logic [7:0] lo, hi, x;
    assign {lo, hi} = a > b ? {b, a} : {a, b};
    assign x = c < hi ? c : hi;
    assign m = x > lo ? x : lo;
endmodule
