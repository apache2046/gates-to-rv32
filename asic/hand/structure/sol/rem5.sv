// x 除以 5 的余数，x 有 16 位
// 16 除以 5 余 1，所以四个十六进制数字相加，余数不变
module rem5 (
    input  logic [15:0] x,
    output logic [2:0]  r
);
    logic [4:0] a, b;                      // 两个数字的和，0 – 30
    logic [3:0] u, v;                      // 折回来以后，0 – 15
    logic [4:0] s;                         // 0 – 30
    logic [3:0] w;
    always_comb begin
        a = {1'b0, x[3:0]}  + {1'b0, x[7:4]};
        b = {1'b0, x[11:8]} + {1'b0, x[15:12]};
        u = a[3:0] + {3'b000, a[4]};       // 第 4 位的权是 16，余 1，加回最低位
        v = b[3:0] + {3'b000, b[4]};
        s = {1'b0, u} + {1'b0, v};
        w = s[3:0] + {3'b000, s[4]};
        case (w)
            4'd0, 4'd5, 4'd10, 4'd15: r = 3'd0;
            4'd1, 4'd6, 4'd11:        r = 3'd1;
            4'd2, 4'd7, 4'd12:        r = 3'd2;
            4'd3, 4'd8, 4'd13:        r = 3'd3;
            default:                  r = 3'd4;
        endcase
    end
endmodule
