// 练习 hex7seg：十六进制七段译码。seg = {g, f, e, d, c, b, a}，1 表示点亮
//
//      a
//    ┌───┐
//  f │   │ b
//    ├─g─┤
//  e │   │ c
//    └───┘
//      d
//
// 现在只会显示 0 和 1。补上 2 到 F
module hex7seg (
    input  logic [3:0] hex,
    output logic [6:0] seg
);
    always_comb begin
        case (hex)
            4'h0:    seg = 7'b011_1111;
            4'h1:    seg = 7'b000_0110;
            // 在这里继续写
            default: seg = 7'b000_0000;
        endcase
    end
endmodule
