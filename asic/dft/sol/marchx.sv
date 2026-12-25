// 练习 marchx 的参考答案：MATS+ 的最后再读一遍。这张表有个名字，叫 March X
module march_table (
    input  logic [1:0] algo,
    input  logic [2:0] line,
    output logic [6:0] el
);
    localparam logic       MORE = 1'b0,  LAST = 1'b1;
    localparam logic       UP   = 1'b0,  DOWN = 1'b1;
    localparam logic       ONE  = 1'b0,  TWO  = 1'b1;
    localparam logic [1:0] R0 = 2'b00, R1 = 2'b01, W0 = 2'b10, W1 = 2'b11, NONE = 2'b00;

    always_comb begin
        case (line)
            3'd0:    el = {MORE, UP,   ONE, W0, NONE};
            3'd1:    el = {MORE, UP,   TWO, R0, W1};
            3'd2:    el = {MORE, DOWN, TWO, R1, W0};
            default: el = {LAST, UP,   ONE, R0, NONE};      // 最后那次 w0 写成功了没有，读了才知道
        endcase
    end
endmodule
