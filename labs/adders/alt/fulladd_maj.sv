// 全加器的另一种写法：cout 直接写成“三个里至少有两个是 1”
module fulladd (
    input  logic a, b, cin,
    output logic sum, cout
);
    assign sum  = a ^ b ^ cin;
    assign cout = (a & b) | (a & cin) | (b & cin);
endmodule
