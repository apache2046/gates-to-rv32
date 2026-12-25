// axil_ticket 的形式验证。没有激励：主设备的全部信号都是端口，由求解器任意取值，只要求它守自己那三条规矩。
module axil_fv #(
    parameter int LIMIT = 4                                  // 该给的响应，几个周期之内一定来
) (
    input logic        clk,
    input logic        rst,
    input logic        awvalid,
    input logic [31:0] awaddr,
    input logic        wvalid,
    input logic [31:0] wdata,
    input logic [3:0]  wstrb,
    input logic        bready,
    input logic        arvalid,
    input logic [31:0] araddr,
    input logic        rready,
    input logic [2:0]  pick                                 // 盯住第几次读，由求解器挑
);
    logic        awready, wready, bvalid, arready, rvalid;
    logic [1:0]  bresp, rresp;
    logic [31:0] rdata;
    logic [2:0]  m_bad;
    logic [5:0]  s_bad;

    axil_ticket                 dut   (.*);
    axil_rules  #(.LIMIT(LIMIT)) rules (.*);

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);       // 从复位开始

    always @(posedge clk) if (!rst) begin
        env:     assume (m_bad == 3'd0);                    // 主设备守规矩
        b_hold:  assert (!s_bad[0]);
        r_hold:  assert (!s_bad[1]);
        b_early: assert (!s_bad[2]);
        r_early: assert (!s_bad[3]);
        resp:    assert (!s_bad[4]);
        answer:  assert (!s_bad[5]);
    end

    // ── 恰好一次：自己数收下了几次对 NEXT 的读。盯住第 pick 次读：如果它读的是 TAKEN，回答必须等于在它之前数到的数 ──
    logic [31:0] count, expect_q;
    logic        ask_taken;
    logic [2:0]  n_ask, n_ans, pick_was;                    // 第几个请求、第几个回答，到 8 就绕回来
    always @(posedge clk) if (started) assume (pick == pick_was);
    always_ff @(posedge clk) begin
        pick_was <= pick;
        if (rst) begin
            {count, n_ask, n_ans, ask_taken} <= 39'd0;
        end else begin
            if (arvalid && arready) begin
                n_ask <= n_ask + 3'd1;
                if (araddr[11:2] == 10'd0) count <= count + 32'd1;
                if (n_ask == pick) begin
                    ask_taken <= (araddr[11:2] == 10'd1);
                    expect_q  <= count;
                end
            end
            if (rvalid && rready) n_ans <= n_ans + 3'd1;
        end
    end
    always @(posedge clk) if (!rst && rvalid && n_ans == pick && ask_taken) once: assert (rdata == expect_q);

`ifdef INVARIANTS
    // ── 不变式：欠着的响应 = 格子里的 + 正举着的。没有这几句，归纳证明会从不可能出现的状态出发 ──
    always @(posedge clk) if (!rst) begin
        i_aw: assert (rules.aw_owe == 4'(dut.aw_full) + 4'(bvalid));
        i_w:  assert (rules.w_owe  == 4'(dut.w_full)  + 4'(bvalid));
        i_ar: assert (rules.ar_owe == 4'(rvalid));
        i_n:  assert (dut.taken == count && n_ask == n_ans + 3'(rvalid));
        i_t:  assert (rules.b_late <= 8'd1 && rules.r_late == 8'd0);
    end
`endif

    // ── 覆盖：连着完成两次写、两次读 ──
    logic [1:0] n_b, n_r;
    always_ff @(posedge clk) begin
        n_b <= rst ? 2'd0 : n_b + 2'(bvalid && bready && n_b != 2'd3);
        n_r <= rst ? 2'd0 : n_r + 2'(rvalid && rready && n_r != 2'd3);
    end
    always @(posedge clk) if (!rst) c_two: cover (n_b == 2'd2 && n_r == 2'd2);
endmodule
