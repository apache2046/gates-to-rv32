// 练习 3.1：十六进制七段译码。seg = {g, f, e, d, c, b, a}，1 表示点亮。
//
//      a
//    ┌───┐
//  f │   │ b
//    ├─g─┤
//  e │   │ c
//    └───┘
//      d
//
// 现在只会显示 0 和 1。补全 case，然后运行 make sim-hex7seg
module hex7seg (
    input  logic [3:0] hex,
    output logic [6:0] seg
);
    always_comb begin
        case (hex)
            4'h0:    seg = 7'b011_1111;
            4'h1:    seg = 7'b000_0110;
            // TODO：2 … F
            default: seg = 7'b000_0000;
        endcase
    end
endmodule
