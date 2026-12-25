// 全加器：p 换了一种写法
module fulladd (
    input  logic a, b, cin,
    output logic sum, cout
);
    logic p;
    assign p    = a | b;
    assign sum  = p ^ cin;
    assign cout = (a & b) | (p & cin);
endmodule
