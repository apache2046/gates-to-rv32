// 全加器：三个 1 位数相加。结果最大是 3，用两位表示：cout 是高位，sum 是低位
module fulladd (
    input  logic a, b, cin,
    output logic sum, cout
);
    logic p;                                // 两个加数里恰好有一个是 1
    assign p    = a ^ b;
    assign sum  = p ^ cin;
    assign cout = (a & b) | (p & cin);
endmodule
