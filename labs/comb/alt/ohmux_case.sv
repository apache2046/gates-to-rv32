// 独热选择器，写成 case (1'b1)：哪一条等于 1，就走哪一条；排在前面的优先
module ohmux (
    input  logic [3:0][7:0] d,
    input  logic [3:0]      hot,
    output logic [7:0]      y
);
    always_comb begin
        y = '0;
        case (1'b1)
            hot[0]:  y = d[0];
            hot[1]:  y = d[1];
            hot[2]:  y = d[2];
            hot[3]:  y = d[3];
            default: y = '0;
        endcase
    end
endmodule
