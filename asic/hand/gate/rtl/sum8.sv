// 八个 16 位的数加在一起。不是乘法器，可是一样要压缩很多加数：usefa.py 拿它当“你自己的设计”的例子
module sum8 (
    input  logic [15:0] a, b, c, d, e, f, g, h,
    output logic [18:0] y
);
    assign y = 19'(a) + 19'(b) + 19'(c) + 19'(d) + 19'(e) + 19'(f) + 19'(g) + 19'(h);
endmodule
