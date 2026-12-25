// 异步 FIFO 的证明。两个时钟是输入：什么时候走、走多快、隔多久，全由求解器挑，同步器里的硬币也由它挑。
// 做法是在流过去的字里面任意挑一个做上记号，盯住它：前面排着几个，轮到它的时候读出来的是不是它。
// 数据只留 1 位宽：FIFO 里每一位走的都是同样的路，由同样的指针管着，一位对了，多少位都对。
module afifo_fv #(
    parameter int WIDTH = 1,
    parameter int DEPTH = 4,
    localparam int AW   = $clog2(DEPTH)
) (
    input logic             wclk,
    input logic             rclk,
    input logic             in_valid,
    input logic [WIDTH-1:0] in_data,
    input logic             out_ready,
    input logic             pick            // 要不要在正在写的这个字上做记号
);
    (* gclk *) logic gclk;                  // 每一小步走一次

    logic             wrst, rrst, in_ready, out_valid;
    logic [WIDTH-1:0] out_data;
    logic [AW:0]      out_count;

    afifo #(.WIDTH(WIDTH), .DEPTH(DEPTH)) dut (.*);

    // ── 复位：先等两边的指针都归零，再各走 3 个沿，让同步器里的旧值流干净，然后才松开 ──
    logic       w_zero = 1'b0, r_zero = 1'b0;
    logic [1:0] nw = '0, nr = '0;
    initial wrst = 1'b1;
    initial rrst = 1'b1;
    always_ff @(posedge wclk) begin
        w_zero <= 1'b1;
        if (w_zero && r_zero && nw != 2'd3) nw <= nw + 1'b1;
        if (nw == 2'd3 && nr == 2'd3) wrst <= 1'b0;
    end
    always_ff @(posedge rclk) begin
        r_zero <= 1'b1;
        if (w_zero && r_zero && nr != 2'd3) nr <= nr + 1'b1;
        if (nw == 2'd3 && nr == 2'd3) rrst <= 1'b0;
    end

    // ── 从外面数：这一步写进去了没有，读出来了没有（用时钟沿到来之前那一步的值判断）──
    logic             wclk_q = 1'b1, rclk_q = 1'b1, push_q = 1'b0, pop_q = 1'b0, pick_q;
    logic [WIDTH-1:0] din_q, dout_q;
    always @(posedge gclk) begin
        wclk_q <= wclk;
        rclk_q <= rclk;
        push_q <= in_valid && in_ready && !wrst;
        pop_q  <= out_valid && out_ready && !rrst;
        pick_q <= pick;
        din_q  <= in_data;
        dout_q <= out_data;
    end
    logic wr, rd;
    assign wr = !wclk_q && wclk && push_q;
    assign rd = !rclk_q && rclk && pop_q;

    logic [AW+1:0]    held = '0, ahead = '0;        // 现在存着几个；做了记号的那个字前面还有几个
    logic             marked = 1'b0;                // 做了记号的字还在里面
    logic [WIDTH-1:0] mark;
    always @(posedge gclk) begin
        held <= held + (AW+2)'(wr) - (AW+2)'(rd);
        if (!marked) begin
            if (wr && pick_q) begin
                marked <= 1'b1;
                mark   <= din_q;
                ahead  <= held - (AW+2)'(rd);
            end
        end else if (rd) begin
            if (ahead == 0) marked <= 1'b0;
            else            ahead  <= ahead - 1'b1;
        end
    end

    always @(posedge gclk) begin
        a_full:  assert (held <= DEPTH);                                    // 没有盖掉还没读走的
        a_empty: assert (!(rd && held == 0));                               // 空的时候没有读
        a_order: assert (!(marked && rd && ahead == 0 && dout_q != mark));  // 轮到它时，读出来的是它
`ifndef DATA_ONLY
        a_count: assert (rrst || out_count <= held);                        // 读出端说的个数不会比真的多
`endif
    end

`ifdef SEEN
    // 上面查的那些情形真的走得到：装满过，做了记号的字读出来过，而且它前面排过队
    logic waited = 1'b0;
    always @(posedge gclk) begin
        if (marked && ahead == 2) waited <= 1'b1;
        c_full: cover (held == DEPTH);
        c_out:  cover (waited && marked && rd && ahead == 0);
    end
`endif
endmodule
