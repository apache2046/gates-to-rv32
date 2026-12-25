// 练习 nolatch：红绿灯的译码电路。它会综合出锁存器，而且不止一处。找出来，修好它
//
// 需求：平时按 phase 亮灯：0 红，1 红加黄，2 绿，3 黄。
//       夜间（night = 1）不看 phase：红、绿都灭，黄灯跟着 blink 闪。
module nolatch (
    input  logic [1:0] phase,
    input  logic       night,
    input  logic       blink,
    output logic       red,
    output logic       yellow,
    output logic       green
);
    // 为了让你先看到仿真里的现象，这里写的是 always @*。改好之后，把它换成 always_comb
    always @* begin
        if (night) begin
            yellow = blink;
        end else begin
            case (phase)
                2'd0: begin red = 1'b1; yellow = 1'b0; green = 1'b0; end
                2'd1: begin red = 1'b1; yellow = 1'b1;               end
                2'd2: begin red = 1'b0; yellow = 1'b0; green = 1'b1; end
            endcase
        end
    end
endmodule
