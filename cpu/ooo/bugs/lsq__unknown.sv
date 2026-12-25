// load / store 队列：访存指令按程序的次序排在这里，从派遣一直待到提交。它管两件事：
//   · 存数到提交的时候才真的写存储器。在那之前，写什么、写到哪里都只记在队列里，作废了就什么也没有发生
//   · 取数可以提前，但不能越过“不知道写到哪里”的存数。前面有存数写的就是这个地方，直接把那个值拿来（forwarding）
// 存储器的回信可以隔很久才来，先后也不一定，靠编号认：编号就是它在队列里的位置
module lsq #(
    parameter int          N         = 8,                // 几格，2 的幂，最多 16
    parameter int          BUSES     = 4,
    parameter logic [31:0] RAM_BASE  = 32'h0000_0000,
    parameter logic [31:0] RAM_BYTES = 32'h0001_0000
) (
    input  logic                   clk,
    input  logic                   rst,
    input  logic                   flush,                // 队列里的全部作废（已经发出去的请求，回信来了也不要）
    // ── 派遣 ──
    input  logic [1:0]             put,
    input  id_ex_t                 in_x0,
    input  id_ex_t                 in_x1,
    input  logic [1:0][5:0]        in_id,
    input  logic [3:0]             in_rdy,               // 操作数 0、1 是第一条的基址和要存的值，2、3 是第二条的
    input  logic [3:0][5:0]        in_tag,
    input  logic [3:0][31:0]       in_val,
    output logic [1:0]             free,
    // ── 结果总线 ──
    input  logic [BUSES-1:0]       cdb_v,
    input  logic [BUSES-1:0][5:0]  cdb_id,
    input  logic [BUSES-1:0][31:0] cdb_val,
    // ── 提交 ──
    input  logic                   rob_some,             // ROB 里有指令
    input  logic [5:0]             rob_head,             // 最老的一条
    input  logic [1:0]             pop,                  // 这个周期提交了几条访存指令
    input  logic                   st_go,                // 提交的是存数：现在就把写请求发出去
    input  logic                   st_second,            // 它是队列里的第二条（第一条同时提交）
    // ── 取数有了结果 ──
    output logic                   ld_v,
    output logic [5:0]             ld_id,
    output logic [31:0]            ld_val,
    // ── 另一种完成：存数的地址和值都齐了；或者地址有问题，要引发异常 ──
    output logic                   st_v,
    output logic [5:0]             st_id,
    output logic                   st_exc,
    output logic [3:0]             st_cause,
    output logic [31:0]            st_tval,
    // ── 访存口 ──
    output logic                   dreq_valid,
    output logic                   dreq_we,
    output logic [31:0]            dreq_addr,
    output logic [31:0]            dreq_wdata,
    output logic [3:0]             dreq_wstrb,
    output logic [3:0]             dreq_id,
    input  logic                   dreq_ready,
    input  logic                   dresp_valid,
    // verilator lint_off UNUSEDSIGNAL
    input  logic [3:0]             dresp_id,
    // verilator lint_on UNUSEDSIGNAL
    input  logic [31:0]            dresp_data,
    // ── 队列里最老的两条的退休记录（只为验证）──
    output rv_pkg::retire_t        ret0,
    output rv_pkg::retire_t        ret1
);
    localparam int IW = $clog2(N);

    logic [IW-1:0] head, tail, tail1, second;            // 最老的一条；下一个空位和再下一个
    logic [IW:0]   cnt;
    assign tail   = head + cnt[IW-1:0];
    assign tail1  = tail + IW'(1);
    assign second = put[0] ? tail1 : tail;

    logic [N-1:0]        we, ra, rb;                     // 是存数；基址到了；要存的值到了
    logic [N-1:0]        ak, flt, dev;                   // 地址算出来了；地址有问题；是设备
    logic [N-1:0]        sent, fin;                      // 请求发出去了；完成了
    logic [N-1:0]        infl;                           // 请求在外面，回信还没有来。作废以后它还要留着，等回信来了这个位置才能再用
    logic [N-1:0][5:0]   id, ta, tb;
    logic [N-1:0][31:0]  a, imm, raw;
    logic [31:0]         b [N], addr [N];                // 这三样要按位去取，写成一格一格的数组
    logic [2:0]          f3 [N];
    logic [N-1:0][3:0]   cause;
    logic [N-1:0][$bits(in_x0)-1:0] x;                   // 整条指令，只有退休记录要用

    always_comb begin
        free = 2'd0;
        if (int'(cnt) < N && !infl[tail])                                    free = 2'd1;
        if (int'(cnt) < N - 1 && !infl[tail] && !infl[tail1])                free = 2'd2;
    end

    // ───────────────────────── 算地址：每个周期一条，最老的先算 ─────────────────────────
    logic          ag, in_ram, in_dev, mis;
    logic [IW-1:0] ai, p;
    logic [31:0]   ea;
    always_comb begin
        ag = 1'b0;
        ai = '0;
        p  = '0;
        for (int n = 0; n < N; n++) begin
            p = head + IW'(n);
            if (!ag && n < int'(cnt) && ra[p] && !ak[p]) begin
                ag = 1'b1;
                ai = p;
            end
        end
    end
    assign ea  = a[ai] + imm[ai];
    assign mis = (f3[ai][1:0] == 2'b01 && ea[0]) || (f3[ai][1:0] == 2'b10 && ea[1:0] != 2'b00);
    pma #(.RAM_BASE (RAM_BASE), .RAM_BYTES (RAM_BYTES)) u_pma (.addr (ea), .ram (in_ram), .device (in_dev));

    // ───────────────────────── 存数在字里占哪几个字节，放好位置的数据 ─────────────────────────
    logic [N-1:0][3:0]  mask;
    logic [N-1:0][31:0] wd;
    always_comb begin
        for (int i = 0; i < N; i++) begin
            case (f3[i][1:0])
                2'b00: begin
                    mask[i] = 4'b0001 << addr[i][1:0];
                    wd[i]   = {4{b[i][7:0]}};
                end
                2'b01: begin
                    mask[i] = 4'b0011 << addr[i][1:0];
                    wd[i]   = {2{b[i][15:0]}};
                end
                default: begin
                    mask[i] = 4'b1111;
                    wd[i]   = b[i];
                end
            endcase
        end
    end

    // ───────────────────────── 挑一条取数 ─────────────────────────
    // 从老到新，每条取数都把比它老的存数看一遍：有一个地址还不知道，就等；写的是同一个地方，就要那个存数的值，离得最近的算数
    logic          lg, lf, stop, hit, full;
    logic [IW-1:0] li, q, s;
    logic [31:0]   lw, word;
    always_comb begin
        lg   = 1'b0;
        lf   = 1'b0;
        li   = '0;
        lw   = '0;
        q    = '0;
        s    = '0;
        stop = 1'b0;
        hit  = 1'b0;
        full = 1'b0;
        word = '0;
        for (int n = 0; n < N; n++) begin
            q    = head + IW'(n);
            stop = 1'b0;
            hit  = 1'b0;
            full = 1'b0;
            word = '0;
            for (int m = 0; m < N; m++) begin
                s = head + IW'(m);
                if (m < n && we[s] && !ak[s] && !ra[s]) stop = 1'b1;
                if (m < n && we[s] && ak[s] && !flt[s] && addr[s][31:2] == addr[q][31:2]
                    && (mask[s] & mask[q]) != 4'd0) begin
                    hit  = 1'b1;
                    full = rb[s] && (mask[s] & mask[q]) == mask[q];          // 要的字节它全有，而且值已经到了
                    word = wd[s];
                end
            end
            // 读设备有副作用，要等到它确定会执行：前面的全部提交了，它就是最老的一条
            if (!lg && n < int'(cnt) && !we[q] && ak[q] && !flt[q] && !sent[q] && !fin[q] && !stop && (!hit || full)
                && (!dev[q] || (rob_some && id[q] == rob_head))) begin
                lg = 1'b1;
                li = q;
                lf = hit;
                lw = word;
            end
        end
    end

    // ───────────────────────── 访存口：提交的存数优先 ─────────────────────────
    logic          ld_fire, live, fw;
    logic [IW-1:0] ws, r, ls;
    logic [31:0]   ld_raw;
    assign ws         = head + IW'(st_second);
    assign dreq_we    = st_go;
    assign dreq_valid = st_go || (lg && !lf && !flush);
    assign dreq_addr  = {st_go ? addr[ws][31:2] : addr[li][31:2], 2'b00};
    assign dreq_wdata = wd[ws];
    assign dreq_wstrb = st_go ? mask[ws] : 4'b0000;
    assign dreq_id    = 4'(li);
    assign ld_fire    = lg && !lf && !flush && !st_go && dreq_ready;

    // 回信：认编号。作废过的请求，sent 已经清掉，回信来了只当没看见
    assign r      = dresp_id[IW-1:0];
    assign live   = dresp_valid && (sent[r] || (ld_fire && r == li)) && !flush;
    assign fw     = lg && lf && !flush && !live;                             // 从队列里拿到的值，等总线空着再送
    assign ld_v   = live || fw;
    assign ls     = live ? r : li;
    assign ld_raw = live ? dresp_data : lw;
    assign ld_id  = id[ls];
    logic [3:0]  unused_strb;
    logic [31:0] unused_wd;
    lsu u_lsu (
        .offset (addr[ls][1:0]), .funct3 (f3[ls]), .we (1'b0), .store_data (32'd0), .wstrb (unused_strb), .wdata (unused_wd),
        .rdata (ld_raw), .load_data (ld_val)
    );

    // ───────────────────────── 另一种完成 ─────────────────────────
    logic [IW-1:0] si, t;
    always_comb begin
        st_v = 1'b0;
        si   = '0;
        t    = '0;
        for (int n = 0; n < N; n++) begin
            t = head + IW'(n);
            if (!st_v && n < int'(cnt) && ak[t] && !fin[t] && (flt[t] || (we[t] && rb[t]))) begin
                st_v = 1'b1;
                si   = t;
            end
        end
    end
    assign st_id    = id[si];
    assign st_exc   = flt[si];
    assign st_cause = cause[si];
    assign st_tval  = addr[si];

    // ───────────────────────── 状态 ─────────────────────────
    always_ff @(posedge clk) begin
        if (rst) begin
            head <= '0;
            cnt  <= '0;
        end else if (flush) begin
            cnt  <= '0;
        end else begin
            head <= head + IW'(pop);
            cnt  <= cnt + (IW + 1)'({1'b0, put[0]} + {1'b0, put[1]}) - (IW + 1)'(pop);
        end
    end
    always_ff @(posedge clk) begin
        if (rst) begin
            infl <= '0;
        end else begin
            if (ld_fire)     infl[li] <= 1'b1;
            if (dresp_valid) infl[r]  <= 1'b0;                               // 当个周期就回信的，等于没有出去过
        end
    end

    always_ff @(posedge clk) begin
        for (int i = 0; i < N; i++)
            for (int k = 0; k < BUSES; k++) begin
                if (cdb_v[k] && !ra[i] && ta[i] == cdb_id[k]) begin
                    ra[i] <= 1'b1;
                    a[i]  <= cdb_val[k];
                end
                if (cdb_v[k] && !rb[i] && tb[i] == cdb_id[k]) begin
                    rb[i] <= 1'b1;
                    b[i]  <= cdb_val[k];
                end
            end
        if (ag) begin
            ak[ai]    <= 1'b1;
            addr[ai]  <= ea;
            dev[ai]   <= in_dev;
            flt[ai]   <= mis || !(in_ram || in_dev);
            cause[ai] <= {2'b01, we[ai], !mis};                              // 4、5 取数，6、7 存数；单数是“这个地址上什么都没有”
        end
        if (ld_fire) sent[li] <= 1'b1;
        if (ld_v) begin
            fin[ls] <= 1'b1;
            raw[ls] <= ld_raw;
        end
        if (st_v) fin[si] <= 1'b1;
        if (rst || flush) sent <= '0;
        if (put[0]) begin
            ak[tail]   <= 1'b0;
            flt[tail]  <= 1'b0;
            dev[tail]  <= 1'b0;
            sent[tail] <= 1'b0;
            fin[tail]  <= 1'b0;
            x[tail]    <= in_x0;
            we[tail]   <= in_x0.ctrl.mem_we;
            f3[tail]   <= in_x0.insn[14:12];
            imm[tail]  <= in_x0.imm;
            id[tail]   <= in_id[0];
            ra[tail]   <= in_rdy[0];
            ta[tail]   <= in_tag[0];
            a[tail]    <= in_val[0];
            rb[tail]   <= in_rdy[1];
            tb[tail]   <= in_tag[1];
            b[tail]    <= in_val[1];
        end
        if (put[1]) begin
            ak[second]   <= 1'b0;
            flt[second]  <= 1'b0;
            dev[second]  <= 1'b0;
            sent[second] <= 1'b0;
            fin[second]  <= 1'b0;
            x[second]    <= in_x1;
            we[second]   <= in_x1.ctrl.mem_we;
            f3[second]   <= in_x1.insn[14:12];
            imm[second]  <= in_x1.imm;
            id[second]   <= in_id[1];
            ra[second]   <= in_rdy[2];
            ta[second]   <= in_tag[2];
            a[second]    <= in_val[2];
            rb[second]   <= in_rdy[3];
            tb[second]   <= in_tag[3];
            b[second]    <= in_val[3];
        end
    end

    // ───────────────────────── 退休记录 ─────────────────────────
    logic [IW-1:0] head1;
    assign head1 = head + IW'(1);
    lsq_record u_rec0 (.x (x[head]),  .flt (flt[head]),  .a (a[head]),  .b (b[head]),  .addr (addr[head]),  .raw (raw[head]),  .ret (ret0));
    lsq_record u_rec1 (.x (x[head1]), .flt (flt[head1]), .a (a[head1]), .b (b[head1]), .addr (addr[head1]), .raw (raw[head1]), .ret (ret1));
endmodule
