// 排版：决定四个位置各显示什么。前导零不显示，负号紧挨着最左边的数字
module layout (
    input  logic [4:0][3:0] bcd,
    input  logic            neg, div0,
    output logic [3:0][3:0] code        // 0 – 9 是数字，其余见 seg7.sv
);
    localparam logic [3:0] MINUS = 4'd10, LET_E = 4'd11, LET_R = 4'd12, BLANK = 4'd15;

    logic [3:0]      lead;              // lead[i]：第 i 位和它左边全是 0，不用显示
    logic [3:0][3:0] number;
    logic            over;

    assign lead[3] = (bcd[3] == 4'd0);
    assign lead[2] = lead[3] && (bcd[2] == 4'd0);
    assign lead[1] = lead[2] && (bcd[1] == 4'd0);
    assign lead[0] = lead[1] && (bcd[0] == 4'd0);

    assign number[0] = !lead[0] ? bcd[0] : BLANK;
    for (genvar i = 1; i < 4; i++) begin : g_digit
        // 不用显示的位置里，只有紧挨着数字的那一个可能放负号
        assign number[i] = !lead[i] ? bcd[i] : (neg && !lead[i-1]) ? MINUS : BLANK;
    end

    assign over = (bcd[4] != 4'd0);     // 有第五位数字，就是超过了 9999
    assign code = div0 ? {BLANK, LET_E, LET_R, LET_R} : over ? {4{MINUS}} : number;
endmodule
