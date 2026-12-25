// 练习：有符号除法器，结果和 RISC-V 的 DIV、REM 一样。数据通路已经写好，你来写控制它的状态机。
//
// 做法：先把两个数都变成绝对值，用无符号的逐位除法算出商和余数，最后把符号补回去。
//   商   向零取整：-7 ÷ 2 = -3；两个数一正一负时，商要取相反数
//   余数 符号跟着被除数：-7 ÷ 2 余 -1，7 ÷ -2 余 1
//   除数是 0：商是 -1（全 1），余数等于被除数
//   最小的负数 ÷ -1：商装不下，规定还是那个最小的负数，余数 0
//
// 约定：start 高一个周期收下 a、b；busy 为 1 时不理会 start；算完时 done 高一个周期，q、r 保持到下一次。
// 检查：python3 tools/grade.py fsmd sdiv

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

// ── 控制和顶层：在这里写 ──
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

    // 先在纸上填好微操作表：有哪几个状态？每个状态里发哪几个命令？什么条件下走？
    // 然后把下面几行换成你的状态机
    assign {load, abs_a, abs_b, step, neg_q, neg_r} = '0;
    assign {busy, done} = '0;
endmodule
