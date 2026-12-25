// 参考答案：有符号除法器。数据通路和练习里给的一样，状态机有四个状态：收下、取绝对值、做 N 步、补符号

// ── 数据通路：状态机说做什么，它就做什么。这个模块不用改 ──
module sdiv_dp #(
    parameter int N = 8
) (
    input  logic         clk,
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    // 状态机发来的命令，同一个周期里最多只能有一组
    input  logic         load,              // 收下 a、b
    input  logic         abs_a,             // 被除数取相反数
    input  logic         abs_b,             // 除数取相反数（可以和 abs_a 同时）
    input  logic         step,              // 做一步：求出商的一位
    input  logic         neg_q,             // 商取相反数
    input  logic         neg_r,             // 余数取相反数（可以和 neg_q 同时）
    // 报告给状态机的情况
    output logic         a_neg,             // 刚收下的被除数是负数（load 之后一直有效）
    output logic         b_neg,             // 刚收下的除数是负数
    output logic         b_zero,            // 除数是 0
    output logic         last,              // 正在做的是第 N 步，也就是最后一步
    output logic [N-1:0] q,
    output logic [N-1:0] r
);
    logic [N-1:0]         dvsr;
    logic [$clog2(N)-1:0] cnt;
    logic [N:0]           shifted, diff;

    assign shifted = {r, q[N-1]};
    assign diff    = shifted - {1'b0, dvsr};
    assign b_zero  = (dvsr == '0);
    assign last    = (cnt == $clog2(N)'(N - 1));

    always_ff @(posedge clk) begin
        if (load) begin
            q     <= a;                     // q 起初装着被除数
            dvsr  <= b;
            r     <= '0;
            cnt   <= '0;
            a_neg <= a[N-1];
            b_neg <= b[N-1];
        end else if (step) begin
            r   <= diff[N] ? shifted[N-1:0] : diff[N-1:0];
            q   <= {q[N-2:0], !diff[N]};
            cnt <= cnt + 1'b1;
        end else begin
            if (abs_a || neg_q) q    <= -q;
            if (abs_b)          dvsr <= -dvsr;
            if (neg_r)          r    <= -r;
        end
    end
endmodule

// ── 控制和顶层 ──
module sdiv #(
    parameter int N = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         start,
    input  logic [N-1:0] a,
    input  logic [N-1:0] b,
    output logic         busy,
    output logic         done,
    output logic [N-1:0] q,
    output logic [N-1:0] r
);
    logic load, abs_a, abs_b, step, neg_q, neg_r;
    logic a_neg, b_neg, b_zero, last;

    sdiv_dp #(.N(N)) u_dp (.clk, .a, .b, .load, .abs_a, .abs_b, .step, .neg_q, .neg_r,
                           .a_neg, .b_neg, .b_zero, .last, .q, .r);

    typedef enum logic [1:0] {IDLE, ABS, RUN, SIGN} state_t;
    state_t state, next;

    always_ff @(posedge clk) begin
        if (rst) state <= IDLE;
        else     state <= next;
    end

    always_comb begin
        next  = state;
        load  = 1'b0;
        abs_a = 1'b0;
        abs_b = 1'b0;
        step  = 1'b0;
        neg_q = 1'b0;
        neg_r = 1'b0;
        case (state)
            IDLE: if (start) begin
                load = 1'b1;
                next = ABS;
            end
            ABS: begin                              // 两个数都变成绝对值
                abs_a = a_neg;
                abs_b = b_neg;
                next  = RUN;
            end
            RUN: begin
                step = 1'b1;
                if (last) next = SIGN;
            end
            SIGN: begin                             // 把符号补回去
                neg_q = (a_neg != b_neg) && !b_zero;    // 除数是 0 时商已经是全 1，不能再动
                neg_r = a_neg;
                next  = IDLE;
            end
            default: next = IDLE;
        endcase
    end

    assign busy = (state != IDLE);

    always_ff @(posedge clk) begin
        if (rst) done <= 1'b0;
        else     done <= (state == SIGN);
    end
endmodule
