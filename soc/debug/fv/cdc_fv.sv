// 过桥的证明：dmi_cdc.sv。tck 和 clk 什么时候走、走多快、停多久，全由求解器挑；同步器里的硬币也由它挑。
// 调试器这一边守一条规矩：busy 的时候不开始下一次（jtag_dtm.sv 保证的）。
module cdc_fv (
    input logic        tck,
    input logic        clk,
    input logic        want,                // 这一步想不想开始一次访问
    input logic        write,
    input logic [6:0]  addr,
    input logic [31:0] wdata,
    input logic [31:0] dmi_rdata            // 对面给的结果：每一步都可以不一样
);
    (* gclk *) logic gclk;                  // 每一小步走一次

    logic        start, busy, dmi_valid, dmi_write;
    logic [6:0]  last_addr, dmi_addr;
    logic [31:0] rdata, dmi_wdata;
    logic        ready = 1'b0;              // 复位做完了，两边都安静下来以后才许开始
    logic        rst;
    initial rst = 1'b1;
    assign start = want && !busy && ready;
    dmi_cdc dut (.*);

    // ── 开头：clk 走 4 个沿，复位松开；tck 走 3 个沿，ack 传过来 ──
    logic [2:0] nc = 3'd0;
    logic [1:0] nt = 2'd0;
    always_ff @(posedge clk) begin
        if (nc != 3'd4) nc <= nc + 3'd1;
        if (nc == 3'd3) rst <= 1'b0;
    end
    always_ff @(posedge tck) begin
        if (!rst && nt != 2'd3) nt <= nt + 2'd1;
        if (nt == 2'd3) ready <= 1'b1;
    end

    // ── 从外面记账：这一步有没有真的开始一次、做了一次（看时钟沿到来之前那一步的值）──
    logic tck_q = 1'b1, clk_q = 1'b1, start_q = 1'b0, valid_q = 1'b0;
    logic [39:0] ask_q, do_q;
    logic [31:0] answer_q;
    always @(posedge gclk) begin
        tck_q    <= tck;
        clk_q    <= clk;
        start_q  <= start;
        valid_q  <= dmi_valid && !rst;      // 复位的时候，Debug Module 谁的话也不听
        ask_q    <= {write, addr, wdata};
        do_q     <= {dmi_write, dmi_addr, dmi_wdata};
        answer_q <= dmi_rdata;
    end
    logic began, did;
    assign began = !tck_q && tck && start_q;
    assign did   = !clk_q && clk && valid_q;

    logic        open = 1'b0;               // 开始了、对面还没有做
    logic [39:0] asked;                     // 要做的是什么
    logic [31:0] answer;                    // 对面给的结果
    logic        ever = 1'b0;               // 至少做过一次
    always @(posedge gclk) begin
        if (began) begin open <= 1'b1; asked <= ask_q; end
        if (did)   begin open <= 1'b0; answer <= answer_q; ever <= 1'b1; end

        a_ghost: assert (!(did && !open));                          // 没有人要，对面不会自己做：不多
        a_same:  assert (!(did && do_q != asked));                  // 做的就是要的那一次：不错
        a_lost:  assert (!(began && open));                         // 上一次还没做，不会又开始一次：不丢
        a_ready: assert (!ready || busy || !open);                  // busy 落下的时候，对面确实已经做完了
        a_data:  assert (!ready || busy || !ever || rdata == answer);       // 而且结果就是对面给的那一个
    end

`ifdef SEEN
    logic quiet = 1'b1;                     // 开始之后，tck 再也没有动过
    always @(posedge gclk) begin
        if (began) quiet <= 1'b1;
        else if (tck != tck_q) quiet <= 1'b0;
        c_stop: cover (did && ever && quiet);                       // tck 停在那里，对面照样做完
    end
`endif
endmodule
