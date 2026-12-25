// 四张测试表。一行叫一个元素：往哪个方向走，每个格子上依次做哪一两个读写
//   el = {这是最后一行, 从大到小走, 做两个操作, 第一个操作, 第二个操作}
//   操作 = {是不是写, 写的值或者应当读到的值}
module march_table (
    input  logic [1:0] algo,                        // 用哪一张
    input  logic [2:0] line,                        // 第几行
    output logic [6:0] el
);
    localparam logic       MORE = 1'b0,  LAST = 1'b1;
    localparam logic       UP   = 1'b0,  DOWN = 1'b1;
    localparam logic       ONE  = 1'b0,  TWO  = 1'b1;
    localparam logic [1:0] R0 = 2'b00, R1 = 2'b01, W0 = 2'b10, W1 = 2'b11, NONE = 2'b00;

    always_comb begin
        case ({algo, line})
            // 0 号：全写 0 再读，全写 1 再读。1 号是同一张表，但相邻两格的值相反（棋盘格）
            {2'd0, 3'd0}, {2'd1, 3'd0}: el = {MORE, UP,   ONE, W0, NONE};
            {2'd0, 3'd1}, {2'd1, 3'd1}: el = {MORE, UP,   ONE, R0, NONE};
            {2'd0, 3'd2}, {2'd1, 3'd2}: el = {MORE, UP,   ONE, W1, NONE};
            {2'd0, 3'd3}, {2'd1, 3'd3}: el = {LAST, UP,   ONE, R1, NONE};
            // 2 号：MATS+，每个格子 5 次
            {2'd2, 3'd0}:               el = {MORE, UP,   ONE, W0, NONE};
            {2'd2, 3'd1}:               el = {MORE, UP,   TWO, R0, W1};
            {2'd2, 3'd2}:               el = {LAST, DOWN, TWO, R1, W0};
            // 3 号：March C-，每个格子 10 次
            {2'd3, 3'd0}:               el = {MORE, UP,   ONE, W0, NONE};
            {2'd3, 3'd1}:               el = {MORE, UP,   TWO, R0, W1};
            {2'd3, 3'd2}:               el = {MORE, UP,   TWO, R1, W0};
            {2'd3, 3'd3}:               el = {MORE, DOWN, TWO, R0, W1};
            {2'd3, 3'd4}:               el = {MORE, DOWN, TWO, R1, W0};
            {2'd3, 3'd5}:               el = {LAST, UP,   ONE, R0, NONE};
            default:                    el = {LAST, UP,   ONE, R0, NONE};
        endcase
    end
endmodule
