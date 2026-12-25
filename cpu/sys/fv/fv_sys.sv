// core_sys 的形式验证环境（没有 cache、没有 M / A / C 扩展的配置）。
// 总线另一头的一切都是输入，由求解器任意取值：请求什么时候被接受、应答什么时候来、内容是什么。
// 指令的规范用公用的 cpu/tb/rv_spec.sv；这里负责总线的规矩，并把退休口和规范对上。
//
// 本环境不取 CSR、ecall、mret、wfi、fence.i：规范里没有写它们。于是中断一直关着，mtvec 一直是 0。
`ifndef FV_BPRED
`define FV_BPRED 0
`endif
module fv_sys #(
    parameter int BPRED = `FV_BPRED
) (
    input logic        clk,
    input logic        rst,
    input logic        i_a_ready,
    input logic        i_r_valid,
    input logic [31:0] i_r_data,
    input logic        d_a_ready,
    input logic        d_w_ready,
    input logic        d_r_valid,
    input logic [31:0] d_r_data,
    input logic        irq_software,
    input logic        irq_timer,
    input logic        irq_external,
    input logic [63:0] mtime
);
    logic              i_a_valid, i_r_ready, d_a_valid, d_a_write, d_w_valid, d_w_last, d_r_ready;
    logic [31:0]       i_a_addr, d_a_addr, d_w_data;
    logic [7:0]        i_a_len, d_a_len;
    logic [3:0]        d_w_strb;
    sys_pkg::retire_t  ret;
    sys_pkg::perf_t    perf;
    sys_pkg::dbg_cmd_t no_cmd;
    assign no_cmd = '0;

    core_sys #(
        .M_EXT(0), .A_EXT(0), .C_EXT(0), .U_MODE(0),
        .BPRED(BPRED), .BTB_ENTRIES(4), .PHT_ENTRIES(256),
        .IC_BYTES(0), .DC_BYTES(0), .DC_WBUF(0), .FAST_MUL(0), .DEBUG(0)
    ) dut (
        .clk, .rst,
        .ibus_a_valid (i_a_valid), .ibus_a_ready (i_a_ready), .ibus_a_addr (i_a_addr),
        .ibus_a_len (i_a_len), .ibus_r_valid (i_r_valid), .ibus_r_ready (i_r_ready),
        .ibus_r_data (i_r_data), .ibus_r_err (1'b0), .ibus_r_last (1'b1),
        .dbus_a_valid (d_a_valid), .dbus_a_ready (d_a_ready), .dbus_a_addr (d_a_addr),
        .dbus_a_write (d_a_write), .dbus_a_len (d_a_len), .dbus_w_valid (d_w_valid),
        .dbus_w_ready (d_w_ready), .dbus_w_data (d_w_data), .dbus_w_strb (d_w_strb),
        .dbus_w_last (d_w_last), .dbus_r_valid (d_r_valid), .dbus_r_ready (d_r_ready),
        .dbus_r_data (d_r_data), .dbus_r_err (1'b0), .dbus_r_last (1'b1),
        .irq_software, .irq_timer, .irq_external, .mtime,
        .dbg_haltreq (1'b0), .dbg_resumereq (1'b0), .dbg_halted (),
        .dbg_cmd_valid (1'b0), .dbg_cmd_ready (), .dbg_cmd (no_cmd),
        .dbg_rsp_valid (), .dbg_rsp_data (), .dbg_rsp_err (), .perf, .ret
    );

    // 从复位开始
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);
    // 复位之后不再复位；否则求解器会把时间浪费在反复复位上
    always @(posedge clk) if (started) assume (!rst);

    // ───────────────── 总线的规矩 ─────────────────
    // 环境这一边：没有请求就不许应答；写要等请求和数据都收到了才应答
    logic        i_busy, d_busy, d_got_w, d_is_write;
    logic [31:0] i_addr, d_addr;
    always_ff @(posedge clk) begin
        if (rst) {i_busy, d_busy, d_got_w} <= 3'b0;
        else begin
            if (i_a_valid && i_a_ready) begin i_busy <= 1'b1; i_addr <= i_a_addr; end
            else if (i_r_valid) i_busy <= 1'b0;
            if (d_a_valid && d_a_ready) begin
                d_busy     <= 1'b1;
                d_addr     <= d_a_addr;
                d_is_write <= d_a_write;
            end
            else if (d_r_valid) d_busy <= 1'b0;
            if (d_w_valid && d_w_ready) d_got_w <= 1'b1;
            else if (d_r_valid && d_is_write) d_got_w <= 1'b0;
        end
    end
    always @(posedge clk) if (!rst) begin
        assume (!i_r_valid || i_busy);
        assume (!d_r_valid || (d_busy && (!d_is_write || d_got_w)));
        assume (!(d_w_valid && d_w_ready) || !d_got_w);
    end

    // 处理器这一边：等待期间不许变；一次只有一个事务；没有 cache 就没有 burst
    logic        p_i, p_da, p_dw;
    logic [31:0] p_i_addr, p_d_addr, p_d_data;
    logic        p_d_write;
    logic [3:0]  p_d_strb;
    always_ff @(posedge clk) begin
        p_i  <= !rst && i_a_valid && !i_a_ready;
        p_da <= !rst && d_a_valid && !d_a_ready;
        p_dw <= !rst && d_w_valid && !d_w_ready;
        p_i_addr <= i_a_addr;  p_d_addr <= d_a_addr;  p_d_write <= d_a_write;
        p_d_data <= d_w_data;  p_d_strb <= d_w_strb;
    end
    always @(posedge clk) if (!rst) begin
        if (p_i)  a_i_hold: assert (i_a_valid && i_a_addr == p_i_addr);
        if (p_da) a_d_hold: assert (d_a_valid && d_a_addr == p_d_addr && d_a_write == p_d_write);
        if (p_dw) a_w_hold: assert (d_w_valid && d_w_last);
        if (p_dw) a_w_same: assert (d_w_data == p_d_data && d_w_strb == p_d_strb);
        if (i_busy) a_i_one: assert (!i_a_valid);
        if (d_busy) a_d_one: assert (!d_a_valid);
        a_single: assert ((!i_a_valid || i_a_len == 8'd0) && (!d_a_valid || d_a_len == 8'd0));
    end

    // ───────────────── ① 每一条退休的指令，效果都和规范一致 ─────────────────
    logic        s_legal, s_halt, s_uses_rs1, s_uses_rs2;
    logic [4:0]  s_rd;
    logic [31:0] s_rd_data, s_next_pc, s_mem_addr, s_mem_wdata;
    logic [3:0]  s_mem_rmask, s_mem_wmask;
    rv_spec spec (
        .pc (ret.pc), .insn (ret.insn), .rs1_data (ret.rs1_data), .rs2_data (ret.rs2_data),
        .mem_rdata (ret.mem_rdata),
        .legal (s_legal), .halt (s_halt), .uses_rs1 (s_uses_rs1), .uses_rs2 (s_uses_rs2),
        .rd (s_rd), .rd_data (s_rd_data), .next_pc (s_next_pc),
        .mem_addr (s_mem_addr), .mem_rmask (s_mem_rmask), .mem_wmask (s_mem_wmask),
        .mem_wdata (s_mem_wdata)
    );
    // 不取规范没有写的指令；ebreak 可以，它在这里引发断点异常
    always @(posedge clk) assume (i_r_data[6:0] != 7'b1110011 || i_r_data == 32'h0010_0073);
    always @(posedge clk) assume (!(i_r_data[6:0] == 7'b0001111 && i_r_data[14:12] == 3'b001));

    logic        s_mem_used, mis_mem, mis_pc, want_trap;
    assign s_mem_used = (s_mem_rmask | s_mem_wmask) != 4'b0000;
    logic [31:0] want_cause;
    assign mis_mem = ((s_mem_rmask[1] || s_mem_wmask[1]) && s_mem_addr[0])
                     || ((s_mem_rmask[3] || s_mem_wmask[3]) && s_mem_addr[1:0] != 2'b00);
    assign mis_pc     = s_legal && !s_halt && s_next_pc[1:0] != 2'b00;
    assign want_trap  = !s_legal || s_halt || mis_mem || mis_pc;
    assign want_cause = !s_legal ? 32'd2 : mis_pc ? 32'd0 : s_halt ? 32'd3
                        : (s_mem_wmask != 4'b0000) ? 32'd6 : 32'd4;
    always @(posedge clk) if (!rst && ret.valid) begin
        a_trap:    assert (ret.trap == want_trap);
        a_no_intr: assert (!ret.intr);
        if (ret.trap) begin
            a_trap_clean: assert (ret.rd == 5'd0 && (ret.mem_wmask | ret.mem_rmask) == 4'b0000);
            a_trap_pc:    assert (ret.next_pc == 32'd0 && ret.cause == want_cause);
        end else begin
            a_rd:      assert (ret.rd == s_rd && ret.rd_data == s_rd_data);
            a_next_pc: assert (ret.next_pc == s_next_pc);
            a_mem:     assert (ret.mem_rmask == s_mem_rmask && ret.mem_wmask == s_mem_wmask
                               && (!s_mem_used || ret.mem_addr == s_mem_addr)
                               && (s_mem_wmask == 4'b0000 || ret.mem_wdata == s_mem_wdata));
            a_rs1:     assert (!s_uses_rs1 || ret.rs1 == ret.insn[19:15]);
            a_rs2:     assert (!s_uses_rs2 || ret.rs2 == ret.insn[24:20]);
            a_x0_1:    assert (ret.rs1 != 5'd0 || ret.rs1_data == 32'd0);
            a_x0_2:    assert (ret.rs2 != 5'd0 || ret.rs2_data == 32'd0);
        end
    end

    // ───────────────── ② 前后两条指令：pc 接得上，第一条从复位地址开始 ─────────────────
    logic        have_prev;
    logic [31:0] prev_next;
    always_ff @(posedge clk) begin
        if (rst) have_prev <= 1'b0;
        else if (ret.valid) begin
            have_prev <= 1'b1;
            prev_next <= ret.next_pc;
        end
    end
    always @(posedge clk) if (!rst && ret.valid) begin
        a_pc_chain: assert (ret.pc == (have_prev ? prev_next : 32'h8000_0000));
    end

    // ───────────────── ③ 寄存器：读到的一定是最近一次写进去的值 ─────────────────
    (* anyconst *) logic [4:0] watch;
    logic        seen;
    logic [31:0] shadow;
    always_ff @(posedge clk) begin
        if (rst) seen <= 1'b0;
        else if (ret.valid && ret.rd == watch && watch != 5'd0) begin
            seen   <= 1'b1;
            shadow <= ret.rd_data;
        end
    end
    always @(posedge clk) if (!rst && ret.valid && !ret.trap && seen) begin
        a_reg1: assert (ret.rs1 != watch || ret.rs1_data == shadow);
        a_reg2: assert (ret.rs2 != watch || ret.rs2_data == shadow);
    end

    // ───────────────── ④ 取指：总线在一个地址上给出什么，执行的就是什么 ─────────────────
    (* anyconst *) logic [29:0] code_addr;
    (* anyconst *) logic [31:0] code_word;
    always @(posedge clk)
        if (i_r_valid && i_addr[31:2] == code_addr) assume (i_r_data == code_word);
    always @(posedge clk) if (!rst && ret.valid && ret.pc[31:2] == code_addr) begin
        a_fetch: assert (ret.insn == code_word);
    end

    // ─────────────── ⑤ 存储器：盯住任意一个字节，照总线和照程序看，内容始终一样 ───────────────
    (* anyconst *) logic [31:0] byte_addr;
    (* anyconst *) logic [7:0]  byte_init;
    logic [7:0]  bus_byte, arch_byte, w_byte;
    logic        w_hits, d_here;
    assign d_here = d_addr[31:2] == byte_addr[31:2];
    logic [31:0] w_shift, r_shift;
    assign w_shift = d_w_data >> {byte_addr[1:0], 3'b000};
    assign r_shift = d_r_data >> {byte_addr[1:0], 3'b000};
    always_ff @(posedge clk) begin
        if (d_w_valid && d_w_ready) begin
            w_hits <= d_w_strb[byte_addr[1:0]];
            w_byte <= w_shift[7:0];
        end
        // 写在给出应答时才生效
        if (rst) bus_byte <= byte_init;
        else if (d_r_valid && d_is_write && w_hits && d_here) bus_byte <= w_byte;
    end
    always @(posedge clk)
        if (!rst && d_r_valid && !d_is_write && d_here) assume (r_shift[7:0] == bus_byte);

    logic [31:0] dist, ret_w, ret_r;
    logic        hit_r, hit_w;
    assign dist  = byte_addr - ret.mem_addr;
    assign hit_w = ret.valid && !ret.trap && dist < 32'd4 && ret.mem_wmask[dist[1:0]];
    assign hit_r = ret.valid && !ret.trap && dist < 32'd4 && ret.mem_rmask[dist[1:0]];
    assign ret_w = ret.mem_wdata >> {dist[1:0], 3'b000};
    assign ret_r = ret.mem_rdata >> {dist[1:0], 3'b000};
    always_ff @(posedge clk) begin
        if (rst)        arch_byte <= byte_init;
        else if (hit_w) arch_byte <= ret_w[7:0];
    end
    always @(posedge clk) if (!rst && hit_r) begin
        a_load: assert (ret_r[7:0] == arch_byte);
    end

    // ───────────────── 账目：每个周期要么提交一条，要么有一个原因 ─────────────────
    always @(posedge clk) if (started && !rst && !$past(rst)) begin
        a_account: assert (perf.retire != perf.stall);
    end

    // ───────────────── 覆盖：确认这个环境真的走得到这些情形 ─────────────────
    logic [2:0] retired;
    always_ff @(posedge clk)
        if (rst) retired <= 3'd0;
        else if (ret.valid && retired != 3'd7) retired <= retired + 3'd1;
    always @(posedge clk) if (!rst && ret.valid) begin
        c_taken:      cover (ret.insn[6:0] == 7'b1100011 && ret.next_pc != ret.pc + 32'd4);
        c_third:      cover (retired == 3'd2);
        c_load_back:  cover (hit_r && arch_byte != byte_init);
        c_reg:        cover (seen && ret.rs1 == watch && ret.rs2 == watch);
        c_trap:       cover (ret.trap && mis_mem);
    end
endmodule
