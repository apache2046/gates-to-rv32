// 最大公约数，辗转相减：大的减去小的，减到两个数相等。
// 控制和数据通路分开写：上半是“算”的零件，下半是“指挥”的状态机，中间用几根线说话。
//   start 高一个周期：收下 a、b，开始算；正在算的时候（busy 为 1）再给 start 不理会
//   done  高一个周期：算完了，g 是结果，一直保持到下一次 start
module gcd #(
    parameter int N = 16
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         start,
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    output logic         busy,
    output logic         done,
    output logic [N-1:0] g
);
    logic load, sub;                        // 控制信号：状态机发命令，数据通路照做
    logic over;                             // 状态信号：数据通路报告，状态机据此决定

    // ── 数据通路：两个寄存器、一个比较器、一个减法器 ──
    logic [N-1:0] x, y, larger, smaller, diff;
    logic         x_gt_y;

    assign x_gt_y  = (x > y);
    assign over    = (x == y) || (x == '0) || (y == '0);
    assign larger  = x_gt_y ? x : y;
    assign smaller = x_gt_y ? y : x;
    assign diff    = larger - smaller;

    always_ff @(posedge clk) begin
        if (load) begin
            x <= a;
            y <= b;
        end else if (sub) begin
            if (x_gt_y) x <= diff;          // 减完放回原来大的那一个
            else        y <= diff;
        end
    end

    assign g = (x == '0) ? y : x;

    // ── 控制：两个状态 ──
    typedef enum logic {IDLE, RUN} state_t;
    state_t state, next;
    logic   finish;

    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    always_comb begin
        next   = state;
        load   = 1'b0;
        sub    = 1'b0;
        finish = 1'b0;
        case (state)
            IDLE: if (start) begin
                load = 1'b1;
                next = RUN;
            end
            RUN: if (over) begin
                finish = 1'b1;
                next   = IDLE;
            end else begin
                sub = 1'b1;
            end
            default: next = IDLE;
        endcase
    end

    assign busy = (state == RUN);

    always_ff @(posedge clk) begin
        if (rst) done <= 1'b0;
        else     done <= finish;
    end
endmodule
