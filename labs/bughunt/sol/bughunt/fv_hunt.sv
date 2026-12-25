// 形式验证的“测试台”：没有激励，只有问题。全部输入都由求解器挑，
// 问它能不能让被测的 ptimer 和参考模型说出不一样的话。
module fv_hunt (
    input logic        clk,
    input logic        rst,
    input logic        we,
    input logic [2:0]  addr,
    input logic [15:0] wdata,
    input logic        cap
);
    logic [15:0] rdata, want;
    logic        pwm, irq, want_pwm, want_irq;

    ptimer    dut (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                   .rdata(rdata), .cap(cap), .pwm(pwm), .irq(irq));
    ref_model mdl (.clk(clk), .rst(rst), .we(we), .addr(addr), .wdata(wdata),
                   .rdata(want), .cap(cap), .pwm(want_pwm), .irq(want_irq));

    logic [5:0] step = 6'd0;                        // 现在是第几步
    always_ff @(posedge clk) if (step != 6'd63) step <= step + 6'd1;

`ifdef ANYWHERE
    // 任务 anywhere：不复位，两边的寄存器一开始是什么都行。
    // 第 0 步写 CTRL 让定时器停下；第 1 – 8 步什么也不做，把 8 个地址各读一遍，
    // 要求两边读出来一样。停下来的定时器没有秘密：预分频是 0，生效值等于寄存器，
    // cap 的上一个值是 0。所以读得到的都一样，两边就完全一样。
    localparam logic [5:0] FIRST = 6'd9;
    logic [5:0] look;
    assign look = step - 6'd1;
    always_comb begin
        if (step < FIRST) begin
            assume (!rst && !cap);
            assume (we == (step == 6'd0));
            if (step == 6'd0) assume (addr == 3'd0 && !wdata[0]);
            else              assume (addr == look[2:0] && rdata == want);
        end
    end
`else
    // 任务 reset：第一步必须复位，以后全部随便，包括再复位一次
    localparam logic [5:0] FIRST = 6'd1;
    always_comb if (step < FIRST) assume (rst);
`endif

    always_comb begin
        if (step >= FIRST) begin
            a_rdata: assert (rdata == want);
            a_pwm:   assert (pwm == want_pwm);
            a_irq:   assert (irq == want_irq);
        end
    end

    // 假设写得太强，会把要紧的情形也排除掉，断言就空洞地通过了。
    // 所以反过来问：亲眼看着它回零，到得了吗？三个标志都在、定时器还在转，到得了吗？
    logic saw0;                                     // 上一步读到 WRAP = 0
    always_ff @(posedge clk) saw0 <= (addr == 3'd6) && !rdata[0];
    always_comb begin
        if (step > FIRST) begin
            c_wrap: cover (saw0 && addr == 3'd6 && rdata[0]);
            c_lost: cover (addr == 3'd6 && rdata[2:0] == 3'b111 && pwm);
        end
    end
endmodule
