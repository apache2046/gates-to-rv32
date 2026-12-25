// 练习 marchx：每个格子只许读写 6 次，写一张表，抓住下面四类毛病的全部：
//   固定为 0 或 1 · 升不上去或降不下来 · 地址译码器错 · 邻居一翻转它就取反
// 现在这张是 MATS+（5 次），还漏掉一些。el 的写法见 march_table.sv
module march_table (
    input  logic [1:0] algo,                        // 这道题用不到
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
            default: el = {LAST, DOWN, TWO, R1, W0};
        endcase
    end
endmodule
