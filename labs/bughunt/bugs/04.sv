// ptimer，第 04 号版本。和规格书至少有一处不符。
module ptimer (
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
    logic        en, one;
    logic [2:0]  ie;
    logic [2:0]  flag;
    logic [7:0]  presc;
    logic [15:0] period, cmp, count, capt;
    logic [7:0]  presc_a, pre;
    logic [15:0] period_a, cmp_a;
    logic        cap_q;

    logic wr_ctrl, wr_presc, wr_period, wr_cmp, wr_flag;
    assign wr_ctrl   = we && (addr == 3'd0);
    assign wr_presc  = we && (addr == 3'd1);
    assign wr_period = we && (addr == 3'd2);
    assign wr_cmp    = we && (addr == 3'd3);
    assign wr_flag   = we && (addr == 3'd6);

    logic tick, wrap, rise;
    assign tick = en && (pre == presc_a);
    assign wrap = tick && (count >= period_a);
    assign rise = cap && !cap_q;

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
            if (!en || wrap) begin
                presc_a  <= presc_n;
                period_a <= period_n;
                cmp_a    <= cmp_n;
            end
        end
    end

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

    always_ff @(posedge clk) begin
        if (rst) begin
            pre   <= 8'd0;
            count <= 16'd0;
        end else begin
            if (!en || tick) pre <= 8'd0;
            else             pre <= pre + 8'd1;
            if (wrap)        count <= 16'd0;
            else if (tick)   count <= count + 16'd1;
        end
    end

    logic [2:0] clr, set;
    logic       held;
    assign clr  = wr_flag ? wdata[2:0] : 3'd0;
    assign held = flag[1] && !clr[1];
    assign set  = {rise && held, rise, wrap};

    initial begin
        cap_q = 1'b0;
        capt  = 16'd0;
        flag  = 3'd0;
    end

    always @(posedge clk) begin
        if (rst) begin
            cap_q <= 1'b0;
            flag  <= 3'd0;
        end else begin
            cap_q <= cap;
            if (rise && !held) capt <= count;
            flag <= (flag & ~clr) | set;
        end
    end

    assign pwm = en && (count < cmp_a);
    assign irq = |(flag & ie);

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
