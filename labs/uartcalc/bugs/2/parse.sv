// 写错的版本。先看验收报告，再来这里找
module parse (
    input  logic           clk,
    input  logic           rst,
    // 字符
    input  logic           in_valid,
    output logic           in_ready,
    input  logic [7:0]     in_char,
    input  logic           in_bad,          // 这个字符之前，有一个字节没有收好
    // 题目
    output logic           out_valid,
    input  logic           out_ready,
    output calc_pkg::job_t out_job
);
    typedef enum logic {FIRST, SECOND} state_t;     // 正在读第几个数

    state_t        state;
    calc_pkg::op_t op, in_op;
    logic [15:0]   a, num;                  // 读完的第一个数；正在读的数
    logic          digits;                  // 正在读的这个数已经有了至少一位
    logic          any;                     // 这道题里有东西：一个不是空白的字符，或者一个坏掉的字节
    logic          bad, big;                // 出过错，记到这道题结束

    logic          is_digit, is_op, is_end, is_space, take;
    logic [19:0]   next;                    // num × 10 + 新来的一位

    assign is_digit = (in_char >= "0") && (in_char <= "9");
    assign is_end   = (in_char == "=");
    assign is_space = (in_char == " ") || (in_char == 8'h0d) || (in_char == 8'h0a);
    assign next     = 20'(num) * 20'd10 + 20'(in_char[3:0]);

    always_comb begin
        is_op = 1'b1;
        case (in_char)
            "+":     in_op = calc_pkg::OP_ADD;
            "-":     in_op = calc_pkg::OP_SUB;
            "*":     in_op = calc_pkg::OP_MUL;
            "/":     in_op = calc_pkg::OP_DIV;
            default: begin
                in_op = calc_pkg::OP_ADD;
                is_op = 1'b0;
            end
        endcase
    end

    // 只有 = 要等下游：题目当场交出去，不另外存一份。空的算式没有题目可交
    assign out_valid = in_valid && is_end && (any || in_bad);
    assign in_ready  = !out_valid || out_ready;
    assign take      = in_valid && in_ready;

    always_comb begin
        out_job.op = op;
        out_job.a  = a;
        out_job.b  = num;
        if (bad || in_bad || state == FIRST || !digits)     out_job.status = calc_pkg::BAD_TEXT;
        else if (big)                                       out_job.status = calc_pkg::TOO_BIG;
        else if (op == calc_pkg::OP_DIV && num == 16'd0)    out_job.status = calc_pkg::DIV_ZERO;
        else                                                out_job.status = calc_pkg::OK;
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state  <= FIRST;
            digits <= 1'b0;
            any    <= 1'b0;
            bad    <= 1'b0;
            big    <= 1'b0;
            num    <= 16'd0;
        end else if (take && is_end) begin          // 一道题结束，从头来
            state  <= FIRST;
            digits <= 1'b0;
            any    <= 1'b0;
            big    <= 1'b0;
            num    <= 16'd0;
        end else if (take) begin
            if (in_bad)    bad <= 1'b1;
            if (!is_space || in_bad) any <= 1'b1;
            if (is_digit) begin
                digits <= 1'b1;
                num    <= next[15:0];
                if (next > 20'd65535) big <= 1'b1;
            end else if (is_op && state == FIRST && digits) begin
                state  <= SECOND;
                digits <= 1'b0;
                num    <= 16'd0;
            end else if (!is_space) begin
                bad <= 1'b1;                        // 运算符来得不是时候，或者是不认识的字符
            end
        end
    end

    always_ff @(posedge clk) begin                  // 不用复位：没有读到运算符之前没有人看
        if (take && is_op && state == FIRST) begin
            a  <= num;
            op <= in_op;
        end
    end
endmodule
