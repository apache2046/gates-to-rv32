// 【先别看】甲、乙、参考模型，三份各写各的，证明它们从复位起永远一模一样：对任何输入，运行多久都成立。
// 归纳要从“任意一个满足断言的状态”出发，所以除了输出相等，还要说清三份的内部状态怎样对应（i_ 开头的断言）。
module fv_same (
    input logic        clk,
    input logic        rst,
    input logic        we,
    input logic [2:0]  addr,
    input logic [15:0] wdata,
    input logic        cap
);
    logic [15:0] rdata_a, rdata_b, rdata_m;
    logic        pwm_a, pwm_b, pwm_m, irq_a, irq_b, irq_m;

    ptimer_a  a (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata), .rdata(rdata_a), .cap(cap), .pwm(pwm_a), .irq(irq_a));
    ptimer_b  b (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata), .rdata(rdata_b), .cap(cap), .pwm(pwm_b), .irq(irq_b));
    ref_model m (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata), .rdata(rdata_m), .cap(cap), .pwm(pwm_m), .irq(irq_m));

    // 第一个时钟沿必须复位，之后随便
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always_comb if (!started) assume (rst);

    always_comb begin
        if (started) begin
            a_rdata: assert (rdata_a == rdata_b && rdata_a == rdata_m);
            a_pwm:   assert (pwm_a == pwm_b && pwm_a == pwm_m);
            a_irq:   assert (irq_a == irq_b && irq_a == irq_m);

            // 软件看得到的寄存器一一相等
            i_ctrl: assert ({a.ie, a.one, a.en} == {b.irq_lost, b.irq_got, b.irq_wrap, b.single, b.run}
                            && {a.ie, a.one, a.en} == {m.ie, m.one, m.en});
            i_regs: assert (a.presc == b.r_presc && a.period == b.r_period && a.cmp == b.r_cmp
                            && a.presc == m.presc && a.period == m.period && a.cmp == m.cmp);
            i_data: assert (a.count == b.now && a.capt == b.snap && a.count == m.count && a.capt == m.capt);
            i_flag: assert (a.flag == {b.f_lost, b.f_got, b.f_wrap} && a.flag == {m.f_lost, m.f_got, m.f_wrap});
            i_seen: assert (a.cap_q == b.seen && a.cap_q == m.cap_was);

            // 运行时，生效值相等；甲的预分频往上数，乙往下数，加起来正好是 PRESC
            if (a.en) begin
                i_used:  assert (a.presc_a == b.u_presc && a.period_a == b.u_period && a.cmp_a == b.u_cmp
                                 && a.presc_a == m.use_presc && a.period_a == m.use_period && a.cmp_a == m.use_cmp);
                i_presc: assert (a.pre <= a.presc_a && b.left == a.presc_a - a.pre && a.pre == m.age);
            end
        end
    end
endmodule
