// 同一段逻辑，中间那一级寄存器的三种摆法。
//
// 逻辑是 y = fold(min(a, b) + c)：比较 a、b，挑小的；加上 c；把和的高低半字异或起来。
// 输入、输出各有一级寄存器，中间还有一级，所以数据进来之后，第三个时钟沿出去。
// 三个模块从外面看完全一样，差别只在中间那一级放在哪里、用什么存：
//
//   pipe_ff     触发器，放在加法之后          前一段：比较、挑选、加     后一段：异或       一长一短
//   pipe_rt     触发器，挪到加法之前          前一段：比较、挑选         后一段：加、异或   差不多长
//   pipe_latch  拆成两排锁存器                一排在加法之前，一排在加法之后

module pipe_ff (
    input  logic        clk,
    input  logic [31:0] a, b, c,
    output logic [31:0] y
);
    logic [31:0] a_q, b_q, c_q, m, t, t_q;

    always_ff @(posedge clk) {a_q, b_q, c_q} <= {a, b, c};

    assign m = (a_q < b_q) ? a_q : b_q;
    assign t = m + c_q;
    always_ff @(posedge clk) t_q <= t;                        // 中间一级：加完再存

    always_ff @(posedge clk) y <= t_q ^ {t_q[15:0], t_q[31:16]};
endmodule

module pipe_rt (
    input  logic        clk,
    input  logic [31:0] a, b, c,
    output logic [31:0] y
);
    logic [31:0] a_q, b_q, c_q, m, m_q, c_q2, t;

    always_ff @(posedge clk) {a_q, b_q, c_q} <= {a, b, c};

    assign m = (a_q < b_q) ? a_q : b_q;
    always_ff @(posedge clk) {m_q, c_q2} <= {m, c_q};         // 中间一级：挑完就存，c 也要陪着多存一次
    assign t = m_q + c_q2;

    always_ff @(posedge clk) y <= t ^ {t[15:0], t[31:16]};
endmodule

module pipe_latch (
    input  logic        clk,
    input  logic [31:0] a, b, c,
    output logic [31:0] y
);
    logic [31:0] a_q, b_q, c_q, m, m_l, c_l, t, t_h;

    always_ff @(posedge clk) {a_q, b_q, c_q} <= {a, b, c};

    assign m = (a_q < b_q) ? a_q : b_q;
    always_latch if (!clk) {m_l, c_l} = {m, c_q};             // 时钟为低时开着：每个周期的后半段
    assign t = m_l + c_l;
    always_latch if (clk) t_h = t;                            // 时钟为高时开着：下个周期的前半段

    always_ff @(posedge clk) y <= t_h ^ {t_h[15:0], t_h[31:16]};
endmodule
