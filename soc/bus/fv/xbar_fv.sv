// mbus_xbar 的形式验证：2 个主设备、2 个从设备（外加默认从设备）。所有输入都由求解器任意取值。
//   假设：左边的主设备守规矩，右边的从设备守规矩。
//   证明：互连在每个口上都守规矩；而且每一拍都在同一个周期里原样通过，不丢、不多、不送错门。
module xbar_fv (
    input logic                               clk,
    input logic                               rst,
    input logic [1:0][mbus_pkg::REQ_W-1:0]    m_req,
    input logic [1:0][mbus_pkg::RSP_W-1:0]    s_rsp
);
    logic [1:0][mbus_pkg::RSP_W-1:0] m_rsp;
    logic [1:0][mbus_pkg::REQ_W-1:0] s_req;

    // 只看最高位：0 开头归从设备 0，10 开头归从设备 1，11 开头没有人认领
    mbus_xbar #(.NM(2), .NS(2), .BASE({32'h8000_0000, 32'h0000_0000}), .MASK({32'hc000_0000, 32'h8000_0000})) dut (.*);

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // ── 规矩：对方的假设，自己的证明 ──
    logic [1:0][3:0] mm_bad, sm_bad;       // 主口上主设备的错；从口上主设备（互连）的错
    logic [1:0][4:0] ms_bad, ss_bad;       // 主口上从设备（互连）的错；从口上从设备的错
    for (genvar i = 0; i < 2; i++) begin : g
        mbus_pkg::req_t mq, sq;
        mbus_pkg::rsp_t mp, sp;
        assign mq = m_req[i];
        assign mp = m_rsp[i];
        assign sq = s_req[i];
        assign sp = s_rsp[i];
        mbus_rules rm (.clk, .rst, .req(mq), .rsp(mp), .m_bad(mm_bad[i]), .s_bad(ms_bad[i]));
        mbus_rules rs (.clk, .rst, .req(sq), .rsp(sp), .m_bad(sm_bad[i]), .s_bad(ss_bad[i]));
    end
    always @(posedge clk) if (!rst) begin
        env_m:  assume (mm_bad == '0);
        env_s:  assume (ss_bad == '0);
        rule_m: assert (ms_bad == '0);
        rule_s: assert (sm_bad == '0);
    end

    // ── 每个主设备正在和谁说话 ──
    logic [1:0] a_m, w_m, r_m, a_s, w_s, r_s;            // 每个口、每个通道这个周期有没有握手
    logic [1:0] live;                                    // 请求已经收下，还没完
    logic [1:0] to_q [2];                                // 收下请求时记住的去向：0、1，或者 2 = 默认从设备
    logic [1:0] to   [2];
    for (genvar i = 0; i < 2; i++) begin : t
        assign a_m[i] = g[i].mq.a_valid && g[i].mp.a_ready;
        assign w_m[i] = g[i].mq.w_valid && g[i].mp.w_ready;
        assign r_m[i] = g[i].mp.r_valid && g[i].mq.r_ready;
        assign a_s[i] = g[i].sq.a_valid && g[i].sp.a_ready;
        assign w_s[i] = g[i].sq.w_valid && g[i].sp.w_ready;
        assign r_s[i] = g[i].sp.r_valid && g[i].sq.r_ready;
        assign to[i]  = live[i] ? to_q[i] : !g[i].mq.a_addr[31] ? 2'd0 : !g[i].mq.a_addr[30] ? 2'd1 : 2'd2;
        always_ff @(posedge clk) begin
            if (rst || (r_m[i] && g[i].mp.r_last)) live[i] <= 1'b0;
            else if (a_m[i]) begin
                live[i] <= 1'b1;
                to_q[i] <= to[i];
            end
        end
    end

    // ── 从口上的每一拍，都恰好是某一个主设备的这一拍，而且一位不差 ──
    for (genvar s = 0; s < 2; s++) begin : p
        logic a0, a1, w0, w1, r0, r1;
        assign a0 = a_m[0] && to[0] == 2'(s) && {g[0].mq.a_addr, g[0].mq.a_write, g[0].mq.a_len} == {g[s].sq.a_addr, g[s].sq.a_write, g[s].sq.a_len};
        assign a1 = a_m[1] && to[1] == 2'(s) && {g[1].mq.a_addr, g[1].mq.a_write, g[1].mq.a_len} == {g[s].sq.a_addr, g[s].sq.a_write, g[s].sq.a_len};
        assign w0 = w_m[0] && to[0] == 2'(s) && {g[0].mq.w_data, g[0].mq.w_strb, g[0].mq.w_last} == {g[s].sq.w_data, g[s].sq.w_strb, g[s].sq.w_last};
        assign w1 = w_m[1] && to[1] == 2'(s) && {g[1].mq.w_data, g[1].mq.w_strb, g[1].mq.w_last} == {g[s].sq.w_data, g[s].sq.w_strb, g[s].sq.w_last};
        assign r0 = r_m[0] && to[0] == 2'(s) && {g[0].mp.r_data, g[0].mp.r_err, g[0].mp.r_last} == {g[s].sp.r_data, g[s].sp.r_err, g[s].sp.r_last};
        assign r1 = r_m[1] && to[1] == 2'(s) && {g[1].mp.r_data, g[1].mp.r_err, g[1].mp.r_last} == {g[s].sp.r_data, g[s].sp.r_err, g[s].sp.r_last};
        always @(posedge clk) if (!rst) begin
            pass_a: assert (a_s[s] == (a0 ^ a1) && !(a0 && a1));
            pass_w: assert (w_s[s] == (w0 ^ w1) && !(w0 && w1));
            pass_r: assert (r_s[s] == (r0 ^ r1) && !(r0 && r1));
            // 反过来：主设备以为送到了从口 s 的，从口 s 真的收到了
            back_a: assert (!(a_m[0] && to[0] == 2'(s) && !a0) && !(a_m[1] && to[1] == 2'(s) && !a1));
            back_w: assert (!(w_m[0] && to[0] == 2'(s) && !w0) && !(w_m[1] && to[1] == 2'(s) && !w1));
            back_r: assert (!(r_m[0] && to[0] == 2'(s) && !r0) && !(r_m[1] && to[1] == 2'(s) && !r1));
        end
    end

    // 没有人认领的地址：每一拍响应都报错
    for (genvar i = 0; i < 2; i++) begin : e
        always @(posedge clk) if (!rst && r_m[i] && to[i] == 2'd2) nobody: assert (g[i].mp.r_err);
    end


`ifdef INVARIANTS
    // ── 归纳证明用的不变式：互连内部的状态，和两边规矩检查器各自记的账，处处对得上 ──
    // H[s][m]：从口 s 正为主设备 m 服务。口 2 是默认从设备
    logic [2:0][1:0] H;
    logic [2:0]      ad, wd, iw;                  // 各从口：请求已收、写数据已收完、是写
    for (genvar s = 0; s < 3; s++) begin : v
        assign H[s]  = dut.g_slave[s].u_port.held;
        assign ad[s] = dut.g_slave[s].u_port.a_done;
        assign wd[s] = dut.g_slave[s].u_port.w_done;
        assign iw[s] = dut.g_slave[s].u_port.is_write;
        always @(posedge clk) if (!rst) begin
            i_onehot: assert (H[s] != 2'b11);
            i_idle:   assert (H[s] != 2'b00 || {ad[s], wd[s], iw[s]} == 3'b000);
            i_wd:     assert (!(ad[s] && !iw[s] && wd[s]));
        end
    end
    for (genvar m = 0; m < 2; m++) begin : u
        logic [2:0] h;                            // 主设备 m 被哪个口接着
        assign h = {H[2][m], H[1][m], H[0][m]};
        always @(posedge clk) if (!rst) begin
            i_one:  assert ((h & (h - 3'd1)) == 3'd0);
            i_live: assert (live[m] == g[m].rm.busy && g[m].rm.busy == ((h & ad) != 3'd0));
            i_wall: assert (g[m].rm.w_all == ((h & wd) != 3'd0));
            i_zero: assert (h != 3'd0 || {g[m].rm.len, g[m].rm.w_cnt, g[m].rm.r_cnt, g[m].rm.w_all, g[m].rm.is_write, g[m].rm.r_wait} == 29'd0);
            if (live[m]) i_dest: assert (h == 3'd1 << to_q[m]);
            // 接上了、请求还没被收下：主设备一定还举着它，而且去向没变
            if (h != 3'd0 && (h & ad) == 3'd0 && (h & wd) != 3'd0) i_early: assert (g[m].rm.a_was[8]);        // 写数据先收完的，一定是写
            if (h != 3'd0 && (h & ad) == 3'd0) i_wait: assert (g[m].rm.a_wait && h == (!g[m].rm.a_was[40] ? 3'd1 : !g[m].rm.a_was[39] ? 3'd2 : 3'd4));
            i_len0: assert (g[m].rm.busy || {g[m].rm.len, g[m].rm.is_write, g[m].rm.r_cnt} == 18'd0);
        end
        for (genvar s = 0; s < 3; s++) begin : w
            always @(posedge clk) if (!rst && H[s][m]) begin
                if (ad[s]) j_iw: assert (g[m].rm.is_write == iw[s]);
            end
        end
        for (genvar s = 0; s < 2; s++) begin : x
            always @(posedge clk) if (!rst && H[s][m]) begin
                j_state: assert ({g[s].rs.busy, g[s].rs.is_write, g[s].rs.w_all, g[s].rs.len, g[s].rs.w_cnt, g[s].rs.r_cnt}
                              == {g[m].rm.busy, g[m].rm.is_write, g[m].rm.w_all, g[m].rm.len, g[m].rm.w_cnt, g[m].rm.r_cnt});
                j_wait:  assert (g[s].rs.a_wait == g[m].rm.a_wait || ad[s]);
                if (g[s].rs.a_wait) j_a: assert (g[m].rm.a_wait && g[s].rs.a_was == g[m].rm.a_was);
                if (g[s].rs.w_wait) j_w: assert (g[m].rm.w_wait && g[s].rs.w_was == g[m].rm.w_was && !wd[s]);
                if (g[m].rm.r_wait) j_r: assert (g[s].rs.r_wait && g[s].rs.r_was == g[m].rm.r_was);
                if (g[s].rs.a_wait) j_n: assert (!ad[s]);
            end
        end
        // 默认从设备：它的状态机和主设备那边的账对得上
        always @(posedge clk) if (!rst && H[2][m]) begin
            k_idle: assert ((dut.g_slave[2].g_default.u_err.state == 2'd0) == !ad[2]);
            k_wr:   assert ((dut.g_slave[2].g_default.u_err.state == 2'd1) == (ad[2] && iw[2] && !wd[2]));
            k_w0:   assert (dut.g_slave[2].g_default.u_err.state != 2'd1 || dut.g_slave[2].g_default.u_err.left == 8'd0);
            if (dut.g_slave[2].g_default.u_err.state == 2'd2)
                k_left: assert ({1'b0, dut.g_slave[2].g_default.u_err.left} == (iw[2] ? 9'd0 : {1'b0, g[m].rm.len} - g[m].rm.r_cnt) && (iw[2] || g[m].rm.r_cnt <= {1'b0, g[m].rm.len}));
            if (ad[2] && !iw[2]) k_none: assert (!wd[2]);
            if (g[m].rm.r_wait) k_r: assert (dut.g_slave[2].g_default.u_err.state == 2'd2 && g[m].rm.r_was == {33'd1, dut.g_slave[2].g_default.u_err.left == 8'd0});
        end
    end
    for (genvar s = 0; s < 2; s++) begin : y
        always @(posedge clk) if (!rst) begin
            j_busy: assert (g[s].rs.busy == ad[s] && g[s].rs.w_all == wd[s]);
            if (H[s] == 2'b00) j_zero: assert ({g[s].rs.len, g[s].rs.w_cnt, g[s].rs.r_cnt, g[s].rs.is_write, g[s].rs.a_wait, g[s].rs.w_wait, g[s].rs.r_wait} == 30'd0);
        end
    end
    always @(posedge clk) if (!rst) begin
        i_code: assert (dut.g_slave[2].g_default.u_err.state != 2'd3);
        if (H[2] == 2'b00) k_free: assert (dut.g_slave[2].g_default.u_err.state == 2'd0);
    end
`endif

    // ── 覆盖：证明不是因为“什么都没发生” ──
    always @(posedge clk) if (!rst) begin
        c_parallel: cover (r_s == 2'b11);                                                    // 两个从设备同一个周期各交一拍
        c_burst:    cover (r_m[0] && g[0].mp.r_last && g[0].rm.len == 8'd3 && !g[0].rm.is_write);   // 走完一次 4 拍的读
        c_queue:    cover (g[0].rm.busy && g[1].mq.a_valid && to[0] == to[1] && !g[1].mp.a_ready);  // 有人在排队
    end
endmodule
