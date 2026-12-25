// 红绿灯的译码电路。平时按 phase 亮灯；夜间红、绿都灭，黄灯跟着 blink 闪
module nolatch (
    input  logic [1:0] phase,
    input  logic       night,
    input  logic       blink,
    output logic       red,
    output logic       yellow,
    output logic       green
);
    always_comb begin
        red    = 1'b0;                  // 默认全灭，下面只写“该亮的”
        yellow = 1'b0;
        green  = 1'b0;
        if (night) begin
            yellow = blink;
        end else begin
            case (phase)
                2'd0:    red = 1'b1;
                2'd1:    begin red = 1'b1; yellow = 1'b1; end
                2'd2:    green = 1'b1;
                default: yellow = 1'b1;
            endcase
        end
    end
endmodule
