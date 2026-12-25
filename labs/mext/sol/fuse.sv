// 练习 fuse 的参考答案
// 乘除单元。两条互不相干的路：
//   · FAST = 1 的乘法是流水线：X 段算四个部分积（FPGA 上正好四块 DSP），M 段把它们加起来。
//     每个周期都能进一条；结果和 load 一样要到 M 段末尾才有，紧跟着用它的指令等一个周期。
//   · 除法（以及 FAST = 0 的乘法）一个周期算一位，指令留在 X 段等到算完。
//     被除数开头的 0 一次跳过 8 位，所以小的数除得快；流水线冲刷时算到一半也作废。
module muldiv #(
    parameter bit FAST = 1'b1
) (
    input  logic        clk,
    input  logic        rst,
    input  logic [2:0]  op,             // funct3：mul mulh mulhsu mulhu div divu rem remu
    input  logic [31:0] a,
    input  logic [31:0] b,
    // 逐位算的一路
    input  logic        start,          // X 段的指令要用它，操作数已经齐了
    input  logic        take,           // 结果这个周期被取走
    input  logic        kill,           // 冲刷
    output logic        done,
    output logic [31:0] result,
    // 流水线乘法
    input  logic        mul_go,         // 指令从 X 进 M
    output logic [31:0] mul_result      // 指令在 M 时有效
);
    // 除法的 op[0] = 1 是无符号；乘法里 mulhsu 的 b、mulhu 的 a 和 b 是无符号
    logic is_div, a_signed, b_signed;
    assign is_div   = op[2];
    assign a_signed = is_div ? !op[0] : (op[1:0] != 2'b11);
    assign b_signed = is_div ? !op[0] : !op[1];

    // ───────────────────────── 流水线乘法 ─────────────────────────
    generate
        if (FAST) begin : g_fast
            // a = ah × 2^16 + al：低半是无符号的 16 位，高半带着符号，17 位
            logic signed [16:0] ah, al, bh, bl;
            assign ah = {a_signed && a[31], a[31:16]};
            assign bh = {b_signed && b[31], b[31:16]};
            assign al = {1'b0, a[15:0]};
            assign bl = {1'b0, b[15:0]};

            logic [31:0]        ll, hh;                             // 高位只是符号的重复，不用留
            logic signed [33:0] lh, hl;
            logic               high;
            always_ff @(posedge clk) if (mul_go) begin
                ll   <= al * bl;
                lh   <= al * bh;
                hl   <= ah * bl;
                hh   <= ah * bh;
                high <= (op[1:0] != 2'b00);                         // mul 要低 32 位，其余要高半
            end

            logic signed [34:0] mid;
            logic [47:0]        top;                                // 乘积的第 63:16 位
            assign mid        = lh + hl;
            assign top        = {hh, ll[31:16]} + {{13{mid[34]}}, mid};
            assign mul_result = high ? top[47:16] : {top[15:0], ll[15:0]};
        end else begin : g_slow
            assign mul_result = 32'd0;
        end
    endgenerate

    // ───────────────────────── 逐位的乘法和除法 ─────────────────────────
    // 除：hi 是余数，lo 的高位是还没用到的被除数、低位是已经算出的商；
    //     每次左移一位，够减就减、商上 1
    // 乘：hi 是累加的高半，lo 的低位是还没用到的乘数；
    //     每次看最低一位，加（或不加）被乘数，再右移一位
    logic        busy, div_q, high_q, neg_q, neg_r, last_sub;
    logic [5:0]  left;                                              // 还剩几位
    logic [32:0] hi, m;
    logic [31:0] lo;

    // 除法先取绝对值，最后再补符号。b = 0 时商规定是全 1、余数是 a，不能再补符号
    logic [31:0] a_abs, b_abs;
    assign a_abs = (a_signed && a[31]) ? -a : a;
    assign b_abs = (b_signed && b[31]) ? -b : b;

    // 乘除共用一个加减法器。两个 33 位的数相加要 34 位才放得下：少了最高一位，
    // 乘法里的进位就会在右移时被当成符号，mulhu 在乘积很大的时候算错
    logic [33:0] step_a, step_b, step_sum, mul_sum;
    logic        step_sub;
    assign step_a   = div_q ? {1'b0, hi[31:0], lo[31]} : {hi[32], hi};
    assign step_b   = {m[32], m};
    assign step_sub = div_q || (last_sub && left == 6'd1);          // 有符号乘数的最高位，权是负的
    assign step_sum = step_a + (step_sub ? ~step_b : step_b) + {33'b0, step_sub};
    assign mul_sum  = lo[0] ? step_sum : step_a;

    logic skip;                                                     // 前 8 位都是 0：商也是 8 个 0
    assign skip = div_q && hi == '0 && lo[31:24] == '0 && left >= 6'd8;

    // 上一次除法：操作数记在这里，商和余数还留在 lo 和 hi 里
    logic [31:0] last_a, last_b;
    logic        last_u, have, again;           // last_u：是无符号的除法
    assign again = have && is_div && a == last_a && b == last_b && op[0] == last_u;

    always_ff @(posedge clk) begin
        if (rst || kill) begin
            busy <= 1'b0;
            have <= 1'b0;                       // 可能正算到一半：hi 和 lo 不能再当结果
        end else if (!busy) begin
            if (start && again) begin           // 结果现成的，换一样交出去就行
                busy   <= 1'b1;
                left   <= 6'd0;
                high_q <= op[1];
            end else if (start) begin
                have     <= is_div;             // 算完之前也不怕：这期间没有别人会来问
                last_a   <= a;
                last_b   <= b;
                last_u   <= op[0];
                busy     <= 1'b1;
                div_q    <= is_div;
                high_q   <= is_div ? op[1] : (op[1:0] != 2'b00);    // 要余数；或者要乘积的高半
                last_sub <= b_signed && !is_div;
                left     <= 6'd32;
                if (is_div && b == 32'd0) begin
                    left  <= 6'd0;
                    hi    <= {1'b0, a};
                    lo    <= '1;
                    neg_q <= 1'b0;
                    neg_r <= 1'b0;
                end else begin
                    hi    <= '0;
                    lo    <= is_div ? a_abs : b;
                    m     <= is_div ? {1'b0, b_abs} : {a_signed && a[31], a};
                    neg_q <= is_div && a_signed && (a[31] != b[31]);
                    neg_r <= is_div && a_signed && a[31];
                end
            end
        end else if (left != 6'd0) begin
            left <= left - (skip ? 6'd8 : 6'd1);
            if (skip) lo <= {lo[23:0], 8'b0};
            else if (div_q) begin
                hi <= step_sum[33] ? step_a[32:0] : step_sum[32:0]; // 减出负数：不够减，恢复原样
                lo <= {lo[30:0], !step_sum[33]};
            end else begin
                {hi, lo} <= {mul_sum, lo[31:1]};                    // 右移一位
            end
        end else if (take) begin
            busy <= 1'b0;
        end
    end

    assign done   = busy && left == 6'd0;
    assign result = high_q ? (neg_r ? -hi[31:0] : hi[31:0]) : (neg_q ? -lo : lo);
endmodule
