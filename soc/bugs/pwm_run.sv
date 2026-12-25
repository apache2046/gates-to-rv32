// PWM：四路输出共用一个计数器，也当第二个定时器用，每走完一圈可以来一次中断。
//   0x00  CTRL      第 0 位 EN：计数器在走；第 1 位 IE：一圈走完就中断
//   0x04  PRESCALE  计数器每 PRESCALE + 1 个时钟周期走一格（16 位）
//   0x08  PERIOD    计数器从 0 走到 PERIOD，再回到 0，所以一圈是 PERIOD + 1 格
//   0x0c  COUNT     现在走到第几格，只读
//   0x10  IP        第 0 位：走完过一圈；写 1 清掉
//   0x20 – 0x2c     DUTY0 – DUTY3：COUNT < DUTY 的时候输出 1。0 = 一直是 0，大于 PERIOD = 一直是 1
// PRESCALE、PERIOD、DUTY 写进去以后，等这一圈走完才换上，所以改到一半的样子不会出现在引脚上。EN = 0 时立刻换上。
// 寄存器都是 32 位的，用 lw / sw 访问；窄的写不起作用。
module pwm (
    input  logic        clk,
    input  logic        rst,
    // APB
    input  logic        psel,
    input  logic        penable,
    input  logic        pwrite,
    input  logic [31:0] paddr,
    input  logic [31:0] pwdata,
    input  logic [3:0]  pstrb,
    output logic [31:0] prdata,
    output logic        pready,
    output logic        pslverr,
    // 引脚与中断
    output logic [3:0]  pwm_out,
    output logic        irq
);
    logic       wr;
    logic [9:0] a;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;
    assign a       = paddr[11:2];
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);

    // ── 每样两份：软件写的（want_）和正在用的 ──
    logic             en, ie, ip;
    logic [15:0]      want_pre, pre;
    logic [31:0]      want_period, period;
    logic [3:0][31:0] want_duty, duty;
    always_ff @(posedge clk) begin
        if (rst) begin
            en          <= 1'b0;
            ie          <= 1'b0;
            want_pre    <= 16'd0;
            want_period <= 32'hffff_ffff;
            want_duty   <= '0;
        end else if (wr) begin
            case (a)
                10'd0:                   {ie, en}    <= pwdata[1:0];
                10'd1:                   want_pre    <= pwdata[15:0];
                10'd2:                   want_period <= pwdata;
                10'd8, 10'd9, 10'd10, 10'd11: want_duty[a[1:0]] <= pwdata;
                default: ;
            endcase
        end
    end

    // ── 分频，计数。wrap：这个周期走完一圈 ──
    logic [15:0] div;
    logic [31:0] count;
    logic        step, wrap;
    assign step = (div == pre);
    assign wrap = en && step && (count == want_period);
    always_ff @(posedge clk) begin
        if (rst || !en || wrap) begin
            div   <= 16'd0;
            count <= 32'd0;
        end else if (step) begin
            div   <= 16'd0;
            count <= count + 32'd1;
        end else begin
            div   <= div + 16'd1;
        end
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            pre    <= 16'd0;
            period <= 32'hffff_ffff;
            duty   <= '0;
        end else if (!en || wrap) begin                      // 只在两圈之间换
            pre    <= want_pre;
            period <= want_period;
            duty   <= want_duty;
        end
    end

    // ── 比较的结果存一级再出去：多位的 count 翻动时，组合逻辑会冒毛刺 ──
    always_ff @(posedge clk)
        for (int i = 0; i < 4; i++) pwm_out[i] <= !rst && en && (count < duty[i]);

    always_ff @(posedge clk) begin
        if (rst)                                 ip <= 1'b0;
        else if (wrap)                           ip <= 1'b1; // 清的同时又走完一圈，记下新的
        else if (wr && a == 10'd4 && pwdata[0])  ip <= 1'b0;
    end
    assign irq = ie && ip;

    always_comb begin
        case (a)
            10'd0:   prdata = {30'd0, ie, en};
            10'd1:   prdata = {16'd0, want_pre};
            10'd2:   prdata = want_period;
            10'd3:   prdata = count;
            10'd4:   prdata = {31'd0, ip};
            10'd8, 10'd9, 10'd10, 10'd11: prdata = want_duty[a[1:0]];
            default: prdata = 32'd0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:12], paddr[1:0]};
endmodule
