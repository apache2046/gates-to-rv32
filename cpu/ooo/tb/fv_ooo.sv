// 乱序处理器的形式验证环境。看的还是退休口，和双发射的 fv_wide.sv 是同一套断言：里面怎样乱序，出口上必须看不出来。
// 不同的只有访存口：几条取数可以同时在外面等，回信什么时候来、谁先回来，都由求解器任意取值。
//
// 三个部件换成了什么都答得出来的替身（tb/any_*.sv）：
//   分支预测   爱猜什么猜什么：不管猜得多离谱，结果都得对
//   乘除部件   结果任意、想算多久算多久：只查结果有没有送到该去的地方，乘除本身由仿真核对
//   CSR        中断想什么时候来就什么时候来；于是 SYSTEM 指令（ebreak 除外）不在这里查
`ifndef CORE
`define CORE core_ooo
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module fv_ooo (
    input logic        clk,
    input logic        rst,
    input logic [63:0] imem_rdata,          // 取到的两条指令：任意 64 位
    input logic        dreq_ready,          // 存储器收不收请求：任意
    input logic        dresp_valid,         // 什么时候回信，回哪一封，数据是什么：任意
    input logic [3:0]  dresp_id,
    input logic [31:0] dresp_data,
    input logic        irq_software,
    input logic        irq_timer,
    input logic        irq_external,
    input logic [63:0] mtime
);
    localparam logic [31:0] RAM_BYTES = 32'h0001_0000;
    localparam logic [31:0] HANDLER   = 32'h0000_0100;           // 和 any_csr.sv 里的一致

    logic            halt, illegal;
    rv_pkg::retire_t ret0, ret1;
    perf_t perf;
    logic [31:0]     imem_addr, dreq_addr, dreq_wdata;
    logic [3:0]      dreq_wstrb, dreq_id;
    logic            dreq_valid, dreq_we;

    `CORE #(.RESET_PC (32'd0), .RAM_BYTES (RAM_BYTES) `CORE_PARAMS) dut (.*);

    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // 前提：取到的不是 CSR、ecall、mret、wfi 这些 SYSTEM 指令（ebreak 除外）
    always @(posedge clk) begin
        assume (imem_rdata[6:0]   != 7'b1110011 || imem_rdata[31:0]  == 32'h0010_0073);
        assume (imem_rdata[38:32] != 7'b1110011 || imem_rdata[63:32] == 32'h0010_0073);
    end

    // ───────────────── ① 每一条退休的指令，效果都和规范一致 ─────────────────
    // 上一条说接下来该去哪里：ret0 接着上个周期的最后一条，ret1 接着 ret0
    logic [31:0] arch_pc;
    always_ff @(posedge clk) begin
        if (rst)             arch_pc <= 32'd0;
        else if (ret1.valid) arch_pc <= ret1.next_pc;
        else if (ret0.valid) arch_pc <= ret0.next_pc;
    end
    fv_record #(.RAM_BYTES (RAM_BYTES), .HANDLER (HANDLER)) r0 (.clk, .rst, .ret (ret0), .arch_pc);
    fv_record #(.RAM_BYTES (RAM_BYTES), .HANDLER (HANDLER)) r1 (.clk, .rst, .ret (ret1), .arch_pc (ret0.next_pc));

    always @(posedge clk) begin
        if (!rst) begin
            a_order: assert (!ret1.valid || ret0.valid);                      // 有第二条，就一定有第一条
            a_halt:  assert (!halt || (ret0.valid && ret0.insn == 32'h0010_0073 && !ret1.valid));
        end
    end

    // ───────────────── ② 寄存器：读到的一定是最近一次写进去的值 ─────────────────
    (* anyconst *) logic [4:0] watch;
    logic        seen = 1'b0, seen1, w0, w1;
    logic [31:0] shadow, shadow1;
    assign w0      = ret0.valid && ret0.rd == watch && watch != 5'd0;
    assign w1      = ret1.valid && ret1.rd == watch && watch != 5'd0;
    assign seen1   = seen || w0;                                              // ret1 看到的，已经包括 ret0 写的
    assign shadow1 = w0 ? ret0.rd_data : shadow;
    always_ff @(posedge clk) begin
        if (rst) seen <= 1'b0;
        else begin
            seen   <= seen1 || w1;
            shadow <= w1 ? ret1.rd_data : shadow1;
        end
    end
    always @(posedge clk) begin
        if (!rst && ret0.valid && !ret0.trap && seen) begin
            a_reg0_rs1: assert (ret0.rs1 != watch || ret0.rs1_data == shadow);
            a_reg0_rs2: assert (ret0.rs2 != watch || ret0.rs2_data == shadow);
        end
        if (!rst && ret1.valid && !ret1.trap && seen1) begin
            a_reg1_rs1: assert (ret1.rs1 != watch || ret1.rs1_data == shadow1);
            a_reg1_rs2: assert (ret1.rs2 != watch || ret1.rs2_data == shadow1);
        end
    end

    // ───────────────── ③ 取指：在一个地址上取到什么，执行的就得是什么 ─────────────────
    (* anyconst *) logic [29:0] code_addr;
    (* anyconst *) logic [31:0] code_word;
    logic [31:0] fetched;
    assign fetched = code_addr[0] ? imem_rdata[63:32] : imem_rdata[31:0];
    always @(posedge clk) if (imem_addr[31:3] == code_addr[29:1]) assume (fetched == code_word);
    always @(posedge clk) begin
        if (!rst && ret0.valid && !(ret0.trap && ret0.cause == 32'd1) && ret0.pc[31:2] == code_addr) begin
            a_fetch0: assert (ret0.insn == code_word);
        end
        if (!rst && ret1.valid && !(ret1.trap && ret1.cause == 32'd1) && ret1.pc[31:2] == code_addr) begin
            a_fetch1: assert (ret1.insn == code_word);
        end
    end

    // ───────────────── ④ 存储器：写进去的字节，之后读得出来；没有执行的指令，不许碰存储器 ─────────────────
    (* anyconst *) logic [31:0] byte_addr;
    (* anyconst *) logic [7:0]  byte_init;
    logic [7:0]  bus_byte, arch_byte, arch_byte1;
    logic        d_go, bus_hit, bus_write, bus_read, now;
    logic [31:0] bus_wdata, bus_rdata;
    assign d_go      = dreq_valid && dreq_ready;
    assign bus_hit   = d_go && dreq_addr[31:2] == byte_addr[31:2];
    assign bus_write = bus_hit && dreq_we && dreq_wstrb[byte_addr[1:0]];
    assign bus_read  = d_go && !dreq_we;
    assign bus_wdata = dreq_wdata >> {byte_addr[1:0], 3'b000};
    assign bus_rdata = dresp_data >> {byte_addr[1:0], 3'b000};
    always_ff @(posedge clk) begin
        if (rst)            bus_byte <= byte_init;
        else if (bus_write) bus_byte <= bus_wdata[7:0];
    end

    // 在外面等着的读：收下请求的那一刻，数就定了。回信可以当个周期就来，也可以过很久；没有请求过的编号不许回信
    logic [15:0] out, watched;                                                // 编号 → 在外面；读的是盯着的那个字
    logic [7:0]  want [16];
    assign now = bus_read && dresp_id == dreq_id;                             // 当个周期就回
    always_ff @(posedge clk) begin
        if (rst) out <= '0;
        else begin
            if (bus_read)    out[dreq_id]  <= 1'b1;
            if (dresp_valid) out[dresp_id] <= 1'b0;
        end
        if (bus_read) begin
            watched[dreq_id] <= bus_hit;
            want[dreq_id]    <= bus_byte;
        end
    end
    always @(posedge clk) begin
        if (!rst && dresp_valid) begin
            assume (out[dresp_id] || now);
            assume (!(out[dresp_id] ? watched[dresp_id] : bus_hit) || bus_rdata[7:0] == (out[dresp_id] ? want[dresp_id] : bus_byte));
        end
        if (!rst && bus_read) begin
            a_reuse: assert (!out[dreq_id]);                                  // 回信还没有来，编号不许再用
        end
    end

    logic [31:0] dist0, dist1, wb0, wb1, rb0, rb1;
    logic        hit_w0, hit_w1, hit_r0, hit_r1;
    assign dist0  = byte_addr - ret0.mem_addr;
    assign dist1  = byte_addr - ret1.mem_addr;
    assign hit_w0 = ret0.valid && !ret0.trap && dist0 < 32'd4 && ret0.mem_wmask[dist0[1:0]];
    assign hit_w1 = ret1.valid && !ret1.trap && dist1 < 32'd4 && ret1.mem_wmask[dist1[1:0]];
    assign hit_r0 = ret0.valid && !ret0.trap && dist0 < 32'd4 && ret0.mem_rmask[dist0[1:0]];
    assign hit_r1 = ret1.valid && !ret1.trap && dist1 < 32'd4 && ret1.mem_rmask[dist1[1:0]];
    assign wb0    = ret0.mem_wdata >> {dist0[1:0], 3'b000};
    assign wb1    = ret1.mem_wdata >> {dist1[1:0], 3'b000};
    assign rb0    = ret0.mem_rdata >> {dist0[1:0], 3'b000};
    assign rb1    = ret1.mem_rdata >> {dist1[1:0], 3'b000};
    assign arch_byte1 = hit_w0 ? wb0[7:0] : arch_byte;
    always_ff @(posedge clk) begin
        if (rst) arch_byte <= byte_init;
        else     arch_byte <= hit_w1 ? wb1[7:0] : arch_byte1;
    end
    always @(posedge clk) begin
        if (!rst && hit_r0) begin
            a_load0: assert (rb0[7:0] == arch_byte);
        end
        if (!rst && hit_r1) begin
            a_load1: assert (rb1[7:0] == arch_byte1);
        end
    end

    // ───────────────── ⑤ 写存储器就是提交：总线上有一次写，这个周期就有一条存数退休，地址也对得上；反过来也一样 ─────────────────
    logic st0, st1;
    assign st0 = ret0.valid && ret0.mem_wmask != 4'b0000;
    assign st1 = ret1.valid && ret1.mem_wmask != 4'b0000;
    always @(posedge clk) begin
        if (!rst) begin
            a_write: assert ((d_go && dreq_we) == (st0 || st1) && !(st0 && st1));
            a_waddr: assert (!(d_go && dreq_we) || dreq_addr[31:2] == (st0 ? ret0.mem_addr[31:2] : ret1.mem_addr[31:2]));
        end
    end

    // ── 覆盖：确认这个环境真的走得到这些情形 ──
    logic [6:0] op0, op1;
    assign op0 = ret0.insn[6:0];
    assign op1 = ret1.insn[6:0];
    always @(posedge clk) begin
        if (!rst) begin
            c_pair:         cover (ret0.valid && ret1.valid && ret0.rd != 5'd0 && ret0.rd == ret1.rd);          // 一对写同一个寄存器
            c_branch_slot1: cover (ret1.valid && op1 == 7'b1100011 && ret1.next_pc != ret1.pc + 32'd4);         // 1 号槽里的分支跳了
            c_trap_slot1:   cover (ret1.valid && ret1.trap && ret0.mem_wmask != 4'b0000);                       // 0 号槽存数，1 号槽引发异常
            c_intr:         cover (ret0.valid && ret0.intr && seen);
            c_store_load:   cover ((hit_r0 && arch_byte != byte_init) || (hit_r1 && arch_byte1 != byte_init));
            c_muldiv:       cover (ret0.valid && op0 == 7'b0110011 && ret0.insn[25] && ret1.valid && ret1.rs1 == watch && seen1);
        end
    end
endmodule

// 一条退休记录：效果和规范一致，地址接得上前一条
module fv_record #(
    parameter logic [31:0] RAM_BYTES = 32'h0001_0000,
    parameter logic [31:0] HANDLER   = 32'h0000_0100
) (
    input logic            clk,
    input logic            rst,
    input rv_pkg::retire_t ret,
    input logic [31:0]     arch_pc                               // 前一条指令说，接下来该执行这里
);
    logic        s_legal, s_halt, s_uses_rs1, s_uses_rs2;
    logic [4:0]  s_rd;
    logic [31:0] s_rd_data, s_next_pc, s_mem_addr, s_mem_wdata;
    logic [3:0]  s_mem_rmask, s_mem_wmask;
    rv_spec spec (
        .pc (ret.pc), .insn (ret.insn), .rs1_data (ret.rs1_data), .rs2_data (ret.rs2_data), .mem_rdata (ret.mem_rdata),
        .legal (s_legal), .halt (s_halt), .uses_rs1 (s_uses_rs1), .uses_rs2 (s_uses_rs2),
        .rd (s_rd), .rd_data (s_rd_data), .next_pc (s_next_pc),
        .mem_addr (s_mem_addr), .mem_rmask (s_mem_rmask), .mem_wmask (s_mem_wmask), .mem_wdata (s_mem_wdata)
    );

    // 规范里没有 M 扩展：乘除指令读两个寄存器、写一个，结果是多少这里不管
    logic md, load, store, half, word, in_ram, in_dev, mapped;
    assign md     = ret.insn[6:0] == 7'b0110011 && ret.insn[31:25] == 7'b0000001;
    assign load   = s_mem_rmask != 4'b0000;
    assign store  = s_mem_wmask != 4'b0000;
    assign half   = s_mem_rmask == 4'b0011 || s_mem_wmask == 4'b0011;
    assign word   = s_mem_rmask == 4'b1111 || s_mem_wmask == 4'b1111;
    assign mapped = in_ram || in_dev;
    pma #(.RAM_BASE (32'd0), .RAM_BYTES (RAM_BYTES)) map (.addr (s_mem_addr), .ram (in_ram), .device (in_dev));

    // 该不该有异常，是哪一种（按手册规定的先后）
    logic        s_trap;
    logic [31:0] s_cause;
    always_comb begin
        s_trap  = 1'b1;
        s_cause = 32'd0;
        if (ret.pc >= RAM_BYTES)                                                     s_cause = 32'd1;
        else if (!s_legal && !md)                                                    s_cause = 32'd2;
        else if (s_next_pc[1:0] != 2'b00)                                            s_cause = 32'd0;
        else if ((half && s_mem_addr[0]) || (word && s_mem_addr[1:0] != 2'b00))      s_cause = store ? 32'd6 : 32'd4;
        else if ((load || store) && !mapped)                                         s_cause = store ? 32'd7 : 32'd5;
        else                                                                         s_trap  = 1'b0;
    end

    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            a_trap: assert (ret.trap == s_trap);
            // 地址接得上。中断 handler 的第一条是例外：它从 HANDLER 开始，而被打断的地方（替身把它放在 cause 里交出来）要接得上
            a_pc:   assert (ret.intr ? ret.pc == HANDLER : ret.pc == arch_pc);
            a_epc:  assert (!ret.intr || ret.trap || ret.cause == {1'b1, arch_pc[30:0]});
            if (ret.trap) begin
                a_trap_clean: assert (ret.rd == 5'd0 && ret.mem_wmask == 4'b0000 && ret.mem_rmask == 4'b0000);
                a_trap_cause: assert (ret.cause == s_cause && ret.next_pc == HANDLER);
            end else begin
                a_rd:      assert (md ? ret.rd == ret.insn[11:7] : ret.rd == s_rd && ret.rd_data == s_rd_data);
                a_next_pc: assert (ret.next_pc == (md ? ret.pc + 32'd4 : s_next_pc));
                a_mem:     assert (ret.mem_rmask == s_mem_rmask && ret.mem_wmask == s_mem_wmask
                                   && (!(load || store) || ret.mem_addr == s_mem_addr) && (!store || ret.mem_wdata == s_mem_wdata));
                a_rs1:     assert (!(s_uses_rs1 || md) || ret.rs1 == ret.insn[19:15]);
                a_rs2:     assert (!(s_uses_rs2 || md) || ret.rs2 == ret.insn[24:20]);
                a_x0:      assert ((ret.rs1 != 5'd0 || ret.rs1_data == 32'd0) && (ret.rs2 != 5'd0 || ret.rs2_data == 32'd0));
            end
        end
    end
endmodule
