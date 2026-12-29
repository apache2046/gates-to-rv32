// 余数：四进制的各位数字相加，余数不变。加两轮，最后剩一个 0 – 9 的小数
module mod3 (
    input  logic [31:0] x,
    output logic [1:0]  r
);
    logic [5:0] s;                         // 16 个数字，每个最大 3，和最大 48
    logic [3:0] t;                         // 再把 s 的三个数字加起来，最大 9
    always_comb begin
        s = '0;
        for (int i = 0; i < 16; i++) s = s + {4'b0, x[2*i +: 2]};
        t = {2'b0, s[5:4]} + {2'b0, s[3:2]} + {2'b0, s[1:0]};
        case (t)
            4'd0, 4'd3, 4'd6, 4'd9: r = 2'd0;
            4'd1, 4'd4, 4'd7:       r = 2'd1;
            4'd2, 4'd5, 4'd8:       r = 2'd2;
            default:                r = 'x;
        endcase
    end
endmodule
