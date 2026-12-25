// ptimer 的参考模型：把规格书一条一条翻译成按次序执行的语句。
// 设计里是“所有寄存器在同一个沿上一起变”，这里是“一件一件做”，
// 思路不同，就不容易和设计犯同一个错。
// 同一个沿上撞在一起的两件事谁先谁后，规格书怎么说，语句就怎么排。
// 随机测试台和形式验证共用这一份。
module ref_model (
    input  logic        clk,
    input  logic        rst,
    input  logic        we,
    input  logic [2:0]  addr,
    input  logic [15:0] wdata,
    output logic [15:0] rdata,
    input  logic        cap,
    output logic        pwm,
    output logic        irq
);
    // 软件看得到的
    logic        en, one, f_wrap, f_got, f_lost;
    logic [2:0]  ie;
    logic [7:0]  presc;
    logic [15:0] period, cmp, count, capt;
    // 软件看不到的：三个生效值；这一格已经过了几个周期；cap 在上一个沿上的值
    logic [7:0]  use_presc, age;
    logic [15:0] use_period, use_cmp;
    logic        cap_was;

    logic running, tick, wrap, rise;

    always @(posedge clk) begin
        // 先看（S4）：这四个判断只用沿之前的值
        running = en;
        tick    = running && (age == use_presc);
        wrap    = tick && !(count < use_period);
        rise    = cap && !cap_was;

        // 标志：先清（S14），再置（S6、S12、S13）；所以又置又清的结果是 1（S15）
        if (we && addr == 3'd6) begin
            if (wdata[0]) f_wrap = 1'b0;
            if (wdata[1]) f_got  = 1'b0;
            if (wdata[2]) f_lost = 1'b0;
        end
        if (wrap) f_wrap = 1'b1;
        if (rise) begin
            if (f_got) f_lost = 1'b1;
            else begin
                f_got = 1'b1;
                capt  = count;                      // 这时 COUNT 还没有动
            end
        end
        cap_was = cap;

        // 计数（S5 – S7）
        if (tick)         age = 8'd0;
        else if (running) age = age + 8'd1;
        else              age = 8'd0;
        if (wrap)         count = 16'd0;
        else if (tick)    count = count + 16'd1;

        // 单次结束在前，软件写寄存器在后：撞在一起时软件说了算（S3、S8）
        if (wrap && one) en = 1'b0;
        if (we) begin
            case (addr)
                3'd0: begin
                    en  = wdata[0];
                    one = wdata[1];
                    ie  = wdata[6:4];
                end
                3'd1: presc  = wdata[7:0];
                3'd2: period = wdata;
                3'd3: cmp    = wdata;
                default: ;
            endcase
        end

        // 生效值最后更新：同一个沿写进来的新值也赶得上（S9、S10）
        if (!running || wrap) begin
            use_presc  = presc;
            use_period = period;
            use_cmp    = cmp;
        end

        // 复位压过一切（S1）
        if (rst) begin
            {en, one, f_wrap, f_got, f_lost} = 5'd0;
            ie         = 3'd0;
            presc      = 8'd0;
            period     = 16'hFFFF;
            cmp        = 16'd0;
            count      = 16'd0;
            capt       = 16'd0;
            use_presc  = 8'd0;
            use_period = 16'hFFFF;
            use_cmp    = 16'd0;
            age        = 8'd0;
            cap_was    = 1'b0;
        end
    end

    // 输出：S11、S16、S2
    assign pwm = en && (count < use_cmp);
    assign irq = (f_wrap && ie[0]) || (f_got && ie[1]) || (f_lost && ie[2]);
    assign rdata = addr == 3'd0 ? {9'd0, ie, 2'd0, one, en}
                 : addr == 3'd1 ? {8'd0, presc}
                 : addr == 3'd2 ? period
                 : addr == 3'd3 ? cmp
                 : addr == 3'd4 ? count
                 : addr == 3'd5 ? capt
                 : addr == 3'd6 ? {13'd0, f_lost, f_got, f_wrap}
                 :                16'd0;
endmodule
