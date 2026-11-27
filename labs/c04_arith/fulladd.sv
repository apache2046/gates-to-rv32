// 一位全加器：三个 1 位数相加，结果是 2 位 {cout, sum}
module fulladd (
    input  logic a,
    input  logic b,
    input  logic cin,
    output logic sum,
    output logic cout
);
    assign sum  = a ^ b ^ cin;                      // 1 的个数是奇数
    assign cout = (a & b) | (a & cin) | (b & cin);  // 至少两个 1
endmodule
