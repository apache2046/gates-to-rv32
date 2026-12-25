// 七段译码。0 – 9 是数字，10 是负号，11 是 E，12 是 r，其余熄灭。
// seg = {g, f, e, d, c, b, a}，1 表示点亮
module seg7 (
    input  logic [3:0] code,
    output logic [6:0] seg
);
    always_comb begin
        case (code)
            4'd0:    seg = 7'b011_1111;
            4'd1:    seg = 7'b000_0110;
            4'd2:    seg = 7'b101_1011;
            4'd3:    seg = 7'b100_1111;
            4'd4:    seg = 7'b110_0110;
            4'd5:    seg = 7'b110_1101;
            4'd6:    seg = 7'b111_1101;
            4'd7:    seg = 7'b000_0111;
            4'd8:    seg = 7'b111_1111;
            4'd9:    seg = 7'b110_1111;
            4'd10:   seg = 7'b100_0000;
            4'd11:   seg = 7'b111_1001;
            4'd12:   seg = 7'b101_0000;
            default: seg = 7'b000_0000;
        endcase
    end
endmodule
