// 练习：用两个半加器搭一个全加器
//   第一个半加器把 a、b 加起来，第二个再加上 cin。两个半加器各送出一个进位，cout 该怎么由它们得到？
//   要求：恰好例化两个 halfadd（端口 a、b、s、c，见 halfadd.sv），除此之外只用一个门。
module fulladd2ha (
    input  logic a, b, cin,
    output logic sum, cout
);
    // 在这里例化两个 halfadd，再写出 cout
    assign sum  = 1'b0;
    assign cout = 1'b0;
endmodule
