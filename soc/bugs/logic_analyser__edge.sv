// 片上逻辑分析仪，0x1007_0000。每个周期把 32 根信号记进一块环形的 RAM，等到触发条件出现，再记一会儿就停，
// 于是触发*之前*发生的事也留了下来。软件随后慢慢读走。
//   0x00  CTRL   写：[0] 1 = 开始记    [1] 1 = 不等条件，立刻触发
//                读：[0] 正在记  [1] 触发过了  [2] 记完了
//   0x04  MASK   哪些位要看
//   0x08  VALUE  这些位要等于多少
//   0x0c  EDGE   这些位还必须是刚刚才变的（只认跳变的那一下）
//   0x10  POST   从触发的那一个算起，再记几个（1 – DEPTH）
//   0x14  DIV    每 DIV + 1 个周期记一个。0 = 每个周期都记
//   0x18  INDEX  下一次读 DATA 读第几个，0 是最早的；读一次自动加一
//   0x1c  DATA   那一个样本
//   0x20  COUNT  一共有几个样本可读
//   0x24  TRIG   触发的那一个是第几个
//   0x28  DEPTH  最多能记几个
module logic_analyser #(
    parameter int AW = 10                       // 深度 = 2 的 AW 次方。10 → 1024 × 32，ECP5 上两块块 RAM
) (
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
    input  logic [31:0] probe                   // 要看的信号，在 soc_top 里接
);
    logic       wr, rd;
    logic [9:0] a;
    assign a       = paddr[11:2];
    assign wr      = psel && penable && pwrite && (pstrb == 4'hf);
    assign rd      = psel && penable && !pwrite;
    assign pready  = 1'b1;
    assign pslverr = 1'b0;

    // ───────────────────────── 设置 ─────────────────────────
    logic [31:0] mask, value, edges;
    logic [AW:0] post;
    logic [15:0] div;
    logic        start, force_now;
    assign start     = wr && a == 10'd0 && pwdata[0];
    assign force_now = wr && a == 10'd0 && pwdata[1];
    always_ff @(posedge clk) begin
        if (rst) begin
            mask  <= 32'd0;
            value <= 32'd0;
            edges <= 32'd0;
            post  <= {2'b01, {(AW - 1){1'b0}}};
            div   <= 16'd0;
        end else if (wr) begin
            case (a)
                10'd1:   mask  <= pwdata;
                10'd2:   value <= pwdata;
                10'd3:   edges <= pwdata;
                10'd4:   post  <= pwdata[AW:0];
                10'd5:   div   <= pwdata[15:0];
                default: ;
            endcase
        end
    end

    // ───────────────────────── 采样 ─────────────────────────
    // 被看的信号先寄存一拍再用：分析仪不该给别人的路添负担。比较的结果再寄存一拍，和样本一起往前走
    logic [31:0]   s1, s2, was;                 // was：上一个记下来的样本，用来找跳变
    logic          t1, t2, hit2;                // t：这个周期该记一个
    logic [15:0]   tick;
    logic          running, triggered, done, forced;
    logic [AW:0]   left, count;
    logic [AW-1:0] wp, trig_at;

    always_ff @(posedge clk) begin
        s1 <= probe;
        t1 <= running && (tick == 16'd0);
        s2 <= s1;
        t2 <= t1;
        if (t1) was <= s1;
        // 错在这里：几位都要求刚刚变，有一位变了它就当真
        hit2 <= ((s1 ^ value) & mask) == 32'd0 && (((s1 ^ was) & edges) != 32'd0 || edges == 32'd0);
        if (rst || start || tick == 16'd0) tick <= rst ? 16'd0 : div;
        else                               tick <= tick - 16'd1;
    end

    logic        we, fire;
    logic [31:0] ram [2**AW];
    logic [31:0] rdata;
    assign we   = running && t2;
    assign fire = we && !triggered && (forced || (hit2 && count != '0));    // 第一个样本没有“上一个”，不算
    always_ff @(posedge clk) begin
        if (rst) begin
            running   <= 1'b0;
            triggered <= 1'b0;
            done      <= 1'b0;
            forced    <= 1'b0;
            count     <= '0;
            left      <= '0;
            wp        <= '0;
        end else if (start) begin
            running   <= 1'b1;
            triggered <= 1'b0;
            done      <= 1'b0;
            forced    <= force_now;
            count     <= '0;
            wp        <= '0;
        end else begin
            if (force_now) forced <= 1'b1;
            if (we) begin
                wp <= wp + 1'b1;
                if (!count[AW]) count <= count + 1'b1;
                if (fire) begin
                    triggered <= 1'b1;
                    trig_at   <= wp;
                    left      <= post - 1'b1;
                end else if (triggered) begin
                    left <= left - 1'b1;
                end
                if ((fire && post <= 1) || (triggered && left == 1)) begin
                    running <= 1'b0;
                    done    <= 1'b1;
                end
            end
        end
    end

    // ───────────────────────── 读出来 ─────────────────────────
    // 记满以后，最早的一个就在下一次要写的地方；没有记满，最早的在 0
    logic [AW-1:0] oldest, index;
    assign oldest = count[AW] ? wp : '0;
    always_ff @(posedge clk) begin
        if (rst || start)                  index <= '0;
        else if (wr && a == 10'd6)         index <= pwdata[AW-1:0];
        else if (rd && a == 10'd7)         index <= index + 1'b1;
    end
    always_ff @(posedge clk) begin
        if (we) ram[wp] <= s2;
        rdata <= (we && wp == oldest + index) ? 'x : ram[oldest + index];   // 还在记的时候不要读
    end

    logic [AW-1:0] trig_index;
    assign trig_index = trig_at - oldest;
    always_comb begin
        case (a)
            10'd0:   prdata = {29'd0, done, triggered, running};
            10'd1:   prdata = mask;
            10'd2:   prdata = value;
            10'd3:   prdata = edges;
            10'd4:   prdata = 32'(post);
            10'd5:   prdata = {16'd0, div};
            10'd6:   prdata = 32'(index);
            10'd7:   prdata = rdata;
            10'd8:   prdata = 32'(count);
            10'd9:   prdata = 32'(trig_index);
            10'd10:  prdata = 32'd1 << AW;
            default: prdata = 32'd0;
        endcase
    end

    logic unused;
    assign unused = &{1'b0, paddr[31:12], paddr[1:0]};
endmodule
