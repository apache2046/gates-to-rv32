// 程序问终端“光标在哪里”（ESC [ 6 n），终端从键盘那条路回答：ESC [ 行 ; 列 R，都是两位十进制数。
// 不问的时候，键盘的字节直接过去。
module cursor_reply (
    input  logic       clk,
    input  logic       rst,
    input  logic       ask,
    input  logic [7:0] row,                  // BCD
    input  logic [7:0] col,
    input  logic       kbd_valid,
    input  logic [7:0] kbd_data,
    output logic       kbd_ready,
    output logic       valid,
    output logic [7:0] data,
    input  logic       ready
);
    logic [3:0] n;                           // 正在发第几个字节，0 = 没有话要说
    assign valid     = (n != 4'd0) || kbd_valid;
    assign kbd_ready = (n == 4'd0) && ready;
    always_comb begin
        case (n)
            4'd0:    data = kbd_data;
            4'd1:    data = 8'h1b;
            4'd2:    data = "[";
            4'd3:    data = {4'h3, row[7:4]};
            4'd4:    data = {4'h3, row[3:0]};
            4'd5:    data = ";";
            4'd6:    data = {4'h3, col[7:4]};
            4'd7:    data = {4'h3, col[3:0]};
            default: data = "R";
        endcase
    end
    always_ff @(posedge clk) begin
        if (rst)                         n <= 4'd0;
        else if (n == 4'd0)              n <= {3'd0, ask};
        else if (ready)                  n <= n[3] ? 4'd0 : n + 4'd1;
    end
endmodule
