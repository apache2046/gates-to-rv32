// 三个字节里大小居中的那一个：照定义写。
module med3 (
    input  logic [7:0] a, b, c,
    output logic [7:0] m
);
    always_comb begin
        if ((a >= b && a <= c) || (a <= b && a >= c)) m = a;
        else if ((b >= a && b <= c) || (b <= a && b >= c)) m = b;
        else m = c;
    end
endmodule
