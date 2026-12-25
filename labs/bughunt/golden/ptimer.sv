// ptimer（甲）：16 位定时器，带预分频、单次模式、PWM、输入捕获和中断。这一份是正确的。
// 规格书在网页项目 3，注释里 S 加数字就是规格书的条目号。
module ptimer (
    input  logic        clk,
    input  logic        rst,                        // 同步复位，高有效
    input  logic        we,                         // 1：这个时钟沿把 wdata 写进 addr 指的寄存器
    input  logic [2:0]  addr,
    input  logic [15:0] wdata,
    output logic [15:0] rdata,                      // addr 指着的寄存器现在的值，组合输出
    input  logic        cap,                        // 捕获输入，已经和 clk 同步
    output logic        pwm,
    output logic        irq
);
    // 软件看得见的寄存器
    logic        en, one;                           // CTRL[1:0]
    logic [2:0]  ie;                                // CTRL[6:4]，和 flag 的三位一一对应
    logic [2:0]  flag;                              // {LOST, GOT, WRAP}
    logic [7:0]  presc;
    logic [15:0] period, cmp, count, capt;
    // 内部状态：PRESC / PERIOD / CMP 的生效值，预分频数到几，cap 在上一个沿上的值
    logic [7:0]  presc_a, pre;
    logic [15:0] period_a, cmp_a;
    logic        cap_q;

    // 写译码
    logic wr_ctrl, wr_presc, wr_period, wr_cmp, wr_flag;
    assign wr_ctrl   = we && (addr == 3'd0);
    assign wr_presc  = we && (addr == 3'd1);
    assign wr_period = we && (addr == 3'd2);
    assign wr_cmp    = we && (addr == 3'd3);
    assign wr_flag   = we && (addr == 3'd6);

    // 这个时钟沿上会发生的三件事，都只看沿之前的值（S4）
    logic tick, wrap, rise;
    assign tick = en && (pre == presc_a);           // 一个节拍（S5）
    assign wrap = tick && (count >= period_a);      // 回零（S6）。写 >= 是因为停下来时 PERIOD 可能被改到 COUNT 以下
    assign rise = cap && !cap_q;                    // cap 的上升沿（S12）

    // PRESC、PERIOD、CMP：软件写的是一份，正在用的是另一份（S9）
    logic [7:0]  presc_n;
    logic [15:0] period_n, cmp_n;
    assign presc_n  = wr_presc  ? wdata[7:0] : presc;
    assign period_n = wr_period ? wdata      : period;
    assign cmp_n    = wr_cmp    ? wdata      : cmp;

    always_ff @(posedge clk) begin
        if (rst) begin
            presc    <= 8'd0;
            period   <= 16'hFFFF;
            cmp      <= 16'd0;
            presc_a  <= 8'd0;
            period_a <= 16'hFFFF;
            cmp_a    <= 16'd0;
        end else begin
            presc  <= presc_n;
            period <= period_n;
            cmp    <= cmp_n;
            if (!en || wrap) begin                  // 从 _n 取：写入和回零撞在一起，新值也赶得上（S10）
                presc_a  <= presc_n;
                period_a <= period_n;
                cmp_a    <= cmp_n;
            end
        end
    end

    // CTRL：软件写排在前面，和单次结束撞在一起时软件说了算（S8）
    always_ff @(posedge clk) begin
        if (rst) begin
            en  <= 1'b0;
            one <= 1'b0;
            ie  <= 3'd0;
        end else if (wr_ctrl) begin
            en  <= wdata[0];
            one <= wdata[1];
            ie  <= wdata[6:4];
        end else if (wrap && one) begin
            en  <= 1'b0;
        end
    end

    // 预分频和计数
    always_ff @(posedge clk) begin
        if (rst) begin
            pre   <= 8'd0;
            count <= 16'd0;
        end else begin
            if (!en || tick) pre <= 8'd0;           // 停下时清零，下次启动从头数（S7）
            else             pre <= pre + 8'd1;
            if (wrap)        count <= 16'd0;
            else if (tick)   count <= count + 16'd1;
        end
    end

    // 捕获和标志
    logic [2:0] clr, set;
    logic       held;                               // GOT 还占着；软件这一拍正在清它，就算已经清掉（S15）
    assign clr  = wr_flag ? wdata[2:0] : 3'd0;
    assign held = flag[1] && !clr[1];
    assign set  = {rise && held, rise, wrap};

    always_ff @(posedge clk) begin
        if (rst) begin
            cap_q <= 1'b0;
            capt  <= 16'd0;
            flag  <= 3'd0;
        end else begin
            cap_q <= cap;
            if (rise && !held) capt <= count;       // 记的是沿之前的 COUNT（S12、S13）
            flag <= (flag & ~clr) | set;            // 先清后置：撞在一起时事件不会丢（S15）
        end
    end

    assign pwm = en && (count < cmp_a);             // S11
    assign irq = |(flag & ie);                      // S16

    always_comb begin
        case (addr)
            3'd0:    rdata = {9'd0, ie, 2'd0, one, en};
            3'd1:    rdata = {8'd0, presc};
            3'd2:    rdata = period;
            3'd3:    rdata = cmp;
            3'd4:    rdata = count;
            3'd5:    rdata = capt;
            3'd6:    rdata = {13'd0, flag};
            default: rdata = 16'd0;
        endcase
    end
endmodule
