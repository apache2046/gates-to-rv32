// 同一段逻辑，三种“存储元件放在哪里、用什么存”的安排（第 19 章：重定时与锁存器借时间）。
//
// 逻辑是 y = fold(min(a, b) + c)：
//     先比较 a、b，挑出小的那个（32 位比较，结果要等进位链走完，再去控制一排选择器）；
//     再加上 c（又一条 32 位进位链，而且要等上一步选完才能开始）；
//     最后把和的高、低半字异或起来（很短）。
// 输入端和输出端各有一级寄存器，中间还有一级：数据进来之后，在第三个时钟沿出去。
// 三个模块的功能完全相同，同一拍进、同一拍出；不同的只是中间那一级。
//
//   pipe_ff     触发器，放在加法之后            前一段：比较、选择、加    后一段：异或       一长一短
//   pipe_rt     触发器，挪到选择和加法之间      前一段：比较、选择        后一段：加、异或   差不多一样长（重定时）
//   pipe_latch  拆成两个锁存器                  低电平透明的放在选择和加法之间，高电平透明的留在加法之后

module pipe_ff (
    input  logic        clk,
    input  logic [31:0] a, b, c,
    output logic [31:0] y
);
    logic [31:0] a_q, b_q, c_q, m, t, t_q;

    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
        c_q <= c;
    end
    assign m = (a_q < b_q) ? a_q : b_q;
    assign t = m + c_q;
    always_ff @(posedge clk) t_q <= t;                        // 中间那一级：加法之后
    always_ff @(posedge clk) y <= t_q ^ {t_q[15:0], t_q[31:16]};
endmodule

module pipe_rt (
    input  logic        clk,
    input  logic [31:0] a, b, c,
    output logic [31:0] y
);
    logic [31:0] a_q, b_q, c_q, m, m_q, c_q2, t;

    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
        c_q <= c;
    end
    assign m = (a_q < b_q) ? a_q : b_q;
    always_ff @(posedge clk) begin                            // 中间那一级：挪到选择和加法之间
        m_q  <= m;
        c_q2 <= c_q;                                          // 加数 c 跟着晚一拍
    end
    assign t = m_q + c_q2;
    always_ff @(posedge clk) y <= t ^ {t[15:0], t[31:16]};
endmodule

module pipe_latch (
    input  logic        clk,
    input  logic [31:0] a, b, c,
    output logic [31:0] y
);
    logic [31:0] a_q, b_q, c_q, m, m_l, c_l, t, t_h;

    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
        c_q <= c;
    end
    assign m = (a_q < b_q) ? a_q : b_q;
    always_latch                                              // 低电平透明：每一拍的后半拍开着
        if (!clk) begin
            m_l = m;
            c_l = c_q;
        end
    assign t = m_l + c_l;
    always_latch                                              // 高电平透明：下一拍的前半拍开着
        if (clk) t_h = t;
    always_ff @(posedge clk) y <= t_h ^ {t_h[15:0], t_h[31:16]};
endmodule
