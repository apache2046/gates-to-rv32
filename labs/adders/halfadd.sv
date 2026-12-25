// 半加器：两个 1 位数相加。s 是本位，c 是进位
module halfadd (
    input  logic a, b,
    output logic s, c
);
    assign s = a ^ b;
    assign c = a & b;
endmodule
