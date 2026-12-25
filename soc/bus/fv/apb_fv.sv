// mbus_apb 的形式验证：主设备守规矩，外设想等多久等多久、想报错就报错。
//   证明：两边的规矩都守住；每一拍数据恰好对应一次 APB 传输，地址、数据、错误都对得上。
module apb_fv (
    input logic                      clk,
    input logic                      rst,
    input logic [mbus_pkg::REQ_W-1:0] req_i,
    input logic [1:0][31:0]          prdata,
    input logic [1:0]                pready,
    input logic [1:0]                pslverr
);
    mbus_pkg::req_t req;
    mbus_pkg::rsp_t rsp;
    logic [1:0]     psel;
    logic           penable, pwrite;
    logic [31:0]    paddr, pwdata;
    logic [3:0]     pstrb;
    assign req = req_i;

    mbus_apb #(.NP(2), .BASE({32'h8000_0000, 32'h0000_0000}), .MASK({32'hc000_0000, 32'h8000_0000})) dut (.*);

    logic [3:0] m_bad;
    logic [4:0] s_bad, a_bad;
    mbus_rules             rm (.clk, .rst, .req, .rsp, .m_bad, .s_bad);
    apb_rules  #(.NP(2))   ra (.clk, .rst, .psel, .penable, .pwrite, .paddr, .pwdata, .pstrb, .pready, .bad(a_bad));

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // ── 参照：从 mbus 一侧记下这次访问，再去核对 APB 一侧 ──
    logic        fire_a, fire_w, fire_r, xfer, claimed;
    logic [31:0] base, wdata, rdata;
    logic [3:0]  strb;
    logic        err;                         // 外设在这次传输上报的错
    logic [8:0]  n_xfer;                      // 这次访问已经做了几次 APB 传输
    assign fire_a  = req.a_valid && rsp.a_ready;
    assign fire_w  = req.w_valid && rsp.w_ready;
    assign fire_r  = rsp.r_valid && req.r_ready;
    assign xfer    = penable && ((psel & pready) != 2'b00);
    assign claimed = (base[31:30] != 2'b11);
    always_ff @(posedge clk) begin
        if (fire_a) begin
            base   <= req.a_addr;
            n_xfer <= 9'd0;
            err    <= 1'b0;
        end
        if (fire_w) begin
            wdata <= req.w_data;
            strb  <= req.w_strb;
        end
        if (xfer) begin
            n_xfer <= n_xfer + 9'd1;
            rdata  <= psel[0] ? prdata[0] : prdata[1];
            err    <= ((psel & pslverr) != 2'b00) || (pwrite && err);
        end
    end

    always @(posedge clk) if (!rst) begin
        env:    assume (m_bad == 4'd0);
        rule_m: assert (s_bad == 5'd0);
        rule_a: assert (a_bad == 5'd0);
        if (xfer) begin
            x_busy: assert (rm.busy && pwrite == rm.is_write);
            x_addr: assert (paddr == base + {21'd0, n_xfer, 2'b00});
            x_sel:  assert (psel == (base[31] ? 2'b10 : 2'b01));
            if (pwrite) x_data: assert (pwdata == wdata && pstrb == strb && n_xfer + 9'd1 == rm.w_cnt);
        end
        if (rsp.r_valid && claimed) begin
            r_once: assert (n_xfer == (rm.is_write ? {1'b0, rm.len} : rm.r_cnt) + 9'd1);     // 恰好一拍一次
            r_err:  assert (rsp.r_err == err);
            if (!rm.is_write) r_data: assert (rsp.r_data == rdata);
        end
        if (rsp.r_valid && !claimed) r_hole: assert (rsp.r_err && n_xfer == 9'd0);
        // 走得通：一次 2 拍的读；一次 2 拍的写，而且外设报了错
        c_burst: cover (fire_r && rsp.r_last && !rm.is_write && rm.len == 8'd1 && claimed);
        c_write: cover (fire_r && rm.is_write && rm.len == 8'd1 && err);
    end

`ifdef INVARIANTS
    // ── 归纳证明用的不变式：桥的状态机走到哪里，两边的账就该是多少 ──
    localparam logic [2:0] WDATA = 3'd1, SETUP = 3'd2, ACCESS = 3'd3, RESP = 3'd4;       // 和 mbus_apb.sv 里 enum 的次序一致
    logic [8:0] len9, w9, r9, left9, n_done;                                           // n_done：已经处理完几拍
    logic       run;
    assign len9   = {1'b0, rm.len};
    assign w9     = rm.w_cnt;
    assign r9     = rm.r_cnt;
    assign left9  = {1'b0, dut.left};
    assign run    = (dut.state == SETUP || dut.state == ACCESS);
    assign n_done = rm.is_write ? w9 - 9'(run) : r9 + 9'(dut.state == RESP);
    always @(posedge clk) if (!rst) begin
        i_code: assert (dut.state <= RESP);
        i_idle: assert ((dut.state == 3'd0) == !rm.busy);
        i_free: assert (rm.busy || {rm.len, rm.w_cnt, rm.r_cnt, rm.w_all, rm.is_write, rm.r_wait, ra.was_setup, ra.was_wait} == 31'd0);
        if (rm.busy) begin
            i_dir:  assert (dut.pwrite == rm.is_write && (rm.is_write || dut.pstrb == 4'd0));
            i_al:   assert (rm.len == 8'd0 || (base[1:0] == 2'd0 && (base[9:2] & rm.len) == 8'd0));
            i_num:  assert (n_xfer == (claimed ? n_done : 9'd0));
            i_err:  assert (claimed ? (dut.err == err || (!rm.is_write && dut.state != RESP)) : (dut.err == (n_done != 9'd0) || !rm.is_write));
        end
        if (rm.busy && rm.is_write) begin
            i_w1: assert (dut.state != WDATA || (!rm.w_all && w9 <= len9 && left9 == len9 - w9 && dut.paddr == base + {21'd0, w9, 2'b00}));
            i_w2: assert (!run || (w9 >= 9'd1 && w9 <= len9 + 9'd1 && left9 == len9 + 9'd1 - w9 && rm.w_all == (w9 == len9 + 9'd1) && dut.paddr == base + {21'd0, n_done, 2'b00}
                                  && dut.pwdata == wdata && dut.pstrb == strb));
            i_w3: assert (dut.state != RESP || (rm.w_all && dut.left == 8'd0 && w9 == len9 + 9'd1));
            i_w4: assert (r9 == 9'd0);
        end
        if (rm.busy && !rm.is_write) begin
            i_r1: assert (w9 == 9'd0 && !rm.w_all && dut.state != WDATA && r9 <= len9 && left9 == len9 - r9 && dut.paddr == base + {21'd0, r9, 2'b00});
            i_r2: assert (dut.state != RESP || (claimed ? dut.rdata == rdata : dut.err));
        end
        i_set:  assert ((!ra.was_setup && !ra.was_wait) || dut.state == ACCESS);
        i_was:  assert (!(ra.was_setup || ra.was_wait) || ra.was == {dut.hit, dut.pwrite, dut.paddr, dut.pwrite ? dut.pwdata : 32'd0, dut.pstrb});
        i_acc:  assert (dut.state != ACCESS || !claimed || ra.was_setup || ra.was_wait);
        i_rw:   assert (!rm.r_wait || (dut.state == RESP && rm.r_was == {rm.is_write ? 32'd0 : dut.rdata, dut.err, rsp.r_last}));
    end
`endif
endmodule
