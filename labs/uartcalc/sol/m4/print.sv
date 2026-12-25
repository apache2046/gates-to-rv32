// 里程碑 4：把一个结果写成一行字符：负号、十进制数字（前面没有多余的 0）、换行。出错的结果是一个字符加换行。
module print (
    input  logic              clk,
    input  logic              rst,
    input  logic              in_valid,
    output logic              in_ready,
    input  calc_pkg::result_t in_result,
    output logic              out_valid,
    input  logic              out_ready,
    output logic [7:0]        out_char
);
    // CONVERT：二进制变十进制，一个周期移进来一位；SKIP：跳过前面的 0；DIGIT：一位一位送
    typedef enum logic [2:0] {IDLE, CONVERT, SIGN, SKIP, DIGIT, ERROR, NEWLINE} state_t;

    state_t              state;
    calc_pkg::result_t   result;            // mag 每个周期左移一位，最高位送进 bcd
    logic [9:0][3:0]     bcd;               // 十位十进制数字，bcd[9] 最高
    logic [9:0][3:0]     fixed;             // 左移之前，不小于 5 的数字先加 3
    logic [4:0]          step;              // 移了几位
    logic [3:0]          left;              // 后面还有几位数字没送

    always_comb begin
        for (int i = 0; i < 10; i++)
            fixed[i] = (bcd[i] >= 4'd5) ? bcd[i] + 4'd3 : bcd[i];
    end

    assign in_ready  = (state == IDLE);
    assign out_valid = (state == SIGN && result.neg) || (state == DIGIT) || (state == ERROR) || (state == NEWLINE);

    always_comb begin
        case (state)
            SIGN:    out_char = "-";
            DIGIT:   out_char = {4'h3, bcd[9]};             // "0" 是 8'h30
            ERROR:   out_char = (result.status == calc_pkg::BAD_TEXT) ? "?" : (result.status == calc_pkg::TOO_BIG) ? "!" : "/";
            default: out_char = 8'h0a;
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= IDLE;
            result <= '0;
            bcd    <= '0;
            step   <= 5'd0;
            left   <= 4'd0;
        end else begin
            case (state)
                IDLE: if (in_valid) begin
                    result <= in_result;
                    bcd    <= '0;
                    step   <= 5'd0;
                    left   <= 4'd9;
                    if (in_result.status == calc_pkg::OK) state <= CONVERT;
                    else                                  state <= ERROR;
                end
                CONVERT: begin
                    bcd        <= {fixed[9][2:0], fixed[8:0], result.mag[31]};
                    result.mag <= result.mag << 1;
                    step       <= step + 5'd1;
                    if (step == 5'd31) state <= SIGN;
                end
                SIGN: if (out_ready || !result.neg) state <= SKIP;
                SKIP: if (bcd[9] == 4'd0 && left != 4'd0) begin     // 最后一位是 0 也要送
                    bcd  <= bcd << 4;
                    left <= left - 4'd1;
                end else begin
                    state <= DIGIT;
                end
                DIGIT: if (out_ready) begin
                    bcd  <= bcd << 4;
                    left <= left - 4'd1;
                    if (left == 4'd0) state <= NEWLINE;
                end
                ERROR:   if (out_ready) state <= NEWLINE;
                NEWLINE: if (out_ready) state <= IDLE;
                default: state <= IDLE;
            endcase
        end
    end
endmodule
