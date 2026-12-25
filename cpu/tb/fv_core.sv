// 处理器的形式验证环境。指令、存储器的内容、存储器什么时候应答，都是模块的输入：由求解器任意取值。
// 只看两样东西：退休口 ret，和处理器伸到外面的总线。所以换一颗处理器（-DCORE=…）不用改这个文件。
//   ONE_PORT     处理器只有一个带握手的存储器口（多周期处理器）
//   TRAPS        处理器有 trap 机制：非法指令、未对齐的访存会引发异常，而不是停下或者乱做
//   MISALIGNED   去掉“访存地址都是对齐的”这条前提
//   MAXGAP=n     再加一条断言：最多空 n 个周期，就得再退休一条
`ifndef CORE
`define CORE core_single
`endif
`ifndef CORE_PARAMS
`define CORE_PARAMS
`endif
module fv_core (
    input logic        clk,
    input logic        rst,
`ifdef ONE_PORT
    input logic        mem_ready,           // 存储器什么时候应答：任意
    input logic [31:0] mem_rdata,           // 应答的数据：任意
`else
    input logic [31:0] imem_rdata,          // 取到的指令：任意 32 位
    input logic [31:0] dmem_rdata,          // 读到的数据：任意 32 位
`endif
    input logic        irq_software,        // 中断请求：任意时刻来（没有这些端口的处理器不受影响）
    input logic        irq_timer,
    input logic        irq_external,
    input logic [63:0] mtime
);
    logic            halt, illegal;
    rv_pkg::retire_t ret;
`ifdef ONE_PORT
    logic            mem_valid;
    logic [31:0]     mem_addr, mem_wdata;
    logic [3:0]      mem_wstrb;
`else
    logic [31:0]     imem_addr, dmem_addr, dmem_wdata;
    logic [3:0]      dmem_wstrb;
    logic            dmem_re;
`endif

    `CORE #(.RESET_PC(32'd0) `CORE_PARAMS) dut (.*);

    // 从复位开始
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // ───────────────── ① 每一条退休的指令，效果都和规范一致 ─────────────────
    logic        s_legal, s_halt, s_uses_rs1, s_uses_rs2;
    logic [4:0]  s_rd;
    logic [31:0] s_rd_data, s_next_pc, s_mem_addr, s_mem_wdata;
    logic [3:0]  s_mem_rmask, s_mem_wmask;

    rv_spec spec (
        .pc (ret.pc), .insn (ret.insn), .mem_rdata (ret.mem_rdata),
        .rs1_data (ret.rs1_data), .rs2_data (ret.rs2_data),
        .legal (s_legal), .halt (s_halt), .uses_rs1 (s_uses_rs1), .uses_rs2 (s_uses_rs2),
        .rd (s_rd), .rd_data (s_rd_data), .next_pc (s_next_pc),
        .mem_addr (s_mem_addr), .mem_wdata (s_mem_wdata),
        .mem_rmask (s_mem_rmask), .mem_wmask (s_mem_wmask)
    );

    // 未对齐：半字的地址不是 2 的倍数，或者字的地址不是 4 的倍数
    logic mis_mem;
    assign mis_mem = ((s_mem_rmask[1] || s_mem_wmask[1]) && s_mem_addr[0])
                     || ((s_mem_rmask[3] || s_mem_wmask[3]) && s_mem_addr[1:0] != 2'b00);

`ifndef TRAPS
`ifndef MISALIGNED
    // 前提：没有 trap 机制的处理器不支持未对齐的访存。用 assume 把这个前提明明白白写下来，
    // 求解器就只考虑对齐的访问。编译时加 -DMISALIGNED 可以去掉它。
    always @(posedge clk) begin
        if (!rst && ret.valid) assume (!mis_mem);
    end
`endif
`endif

    always @(posedge clk) begin
        if (!rst && ret.valid && !ret.trap) begin
            a_legal:   assert (s_legal);                                    // 非法指令不该“执行完”
            a_rd:      assert (ret.rd == s_rd && ret.rd_data == s_rd_data); // 写哪个寄存器、写什么
            a_next_pc: assert (ret.next_pc == s_next_pc);                   // 接下来去哪里
            a_mem:     assert (ret.mem_rmask == s_mem_rmask && ret.mem_wmask == s_mem_wmask
                               && ((s_mem_rmask | s_mem_wmask) == 4'b0000
                                   || ret.mem_addr == s_mem_addr)
                               && (s_mem_wmask == 4'b0000 || ret.mem_wdata == s_mem_wdata));
            a_rs1:     assert (!s_uses_rs1 || ret.rs1 == ret.insn[19:15]);  // 要读的寄存器，确实读了
            a_rs2:     assert (!s_uses_rs2 || ret.rs2 == ret.insn[24:20]);
            a_x0:      assert ((ret.rs1 != 5'd0 || ret.rs1_data == 32'd0)
                               && (ret.rs2 != 5'd0 || ret.rs2_data == 32'd0));
            a_halt:    assert (halt == s_halt);
        end
        if (!rst) begin
            a_illegal: assert (!illegal || !s_legal);                       // 规范之外的才报非法
        end
    end

`ifdef TRAPS
    // ── 有 trap 机制的处理器：该进 trap 的进，不该进的不进；引发异常的指令不留下任何痕迹 ──
    // 本环境不取 CSR、ecall、mret、wfi 这些 SYSTEM 指令（ebreak 除外），因为规范里没有写它们。
    // 于是中断始终关着，mtvec 始终是 0。
`ifdef ONE_PORT
    always @(posedge clk) assume (mem_rdata[6:0] != 7'b1110011 || mem_rdata == 32'h0010_0073);
`else
    always @(posedge clk) assume (imem_rdata[6:0] != 7'b1110011 || imem_rdata == 32'h0010_0073);
`endif
    logic        mis_pc;
    logic [31:0] s_cause;
    assign mis_pc  = s_legal && s_next_pc[1:0] != 2'b00;
    assign s_cause = !s_legal ? 32'd2 : mis_pc ? 32'd0 : (s_mem_wmask != 4'b0000) ? 32'd6 : 32'd4;
    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            a_trap: assert (ret.trap == (!s_legal || mis_mem || mis_pc));
            if (ret.trap) begin
                a_trap_clean: assert (ret.rd == 5'd0 && ret.mem_wmask == 4'b0000
                                      && ret.mem_rmask == 4'b0000);
                a_trap_pc:    assert (ret.next_pc == 32'd0);                // 去 mtvec
                a_trap_cause: assert (ret.cause == s_cause);
            end
            a_no_intr: assert (!ret.intr);                                  // 中断关着，就不该响应
            c_trap_mem:     cover (ret.trap && mis_mem);                    // 这些异常真的走得到
            c_trap_illegal: cover (ret.trap && !s_legal);
        end
    end
`endif

    // ───────────────── ② 指令和指令之间：PC 接得上 ─────────────────
    logic        have_prev = 1'b0;
    logic [31:0] prev_next;
    always_ff @(posedge clk) begin
        if (rst) have_prev <= 1'b0;
        else if (ret.valid) begin
            have_prev <= 1'b1;
            prev_next <= ret.next_pc;
        end
    end
    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            a_pc_chain: assert (ret.pc == (have_prev ? prev_next : 32'd0));   // 第一条从复位地址开始
        end
    end

    // ───────────────── ③ 寄存器：读到的一定是最近一次写进去的值 ─────────────────
    // 求解器任选一个寄存器来盯（整个过程中不变）；记下每次写进去的值，之后每次读都核对
    (* anyconst *) logic [4:0] watch;
    logic        seen = 1'b0;
    logic [31:0] shadow;
    always_ff @(posedge clk) begin
        if (rst) seen <= 1'b0;
        else if (ret.valid && ret.rd == watch && watch != 5'd0) begin
            seen   <= 1'b1;
            shadow <= ret.rd_data;
        end
    end
    always @(posedge clk) begin
        if (!rst && ret.valid && !ret.trap && seen) begin
            a_reg1: assert (ret.rs1 != watch || ret.rs1_data == shadow);
            a_reg2: assert (ret.rs2 != watch || ret.rs2_data == shadow);
        end
    end

    // ───────────────── ④ 取指：在一个地址上取到什么，执行的就得是什么 ─────────────────
    // 求解器任选一个地址来盯，约定这个地址上的内容始终是 code_word
    (* anyconst *) logic [29:0] code_addr;
    (* anyconst *) logic [31:0] code_word;
`ifdef ONE_PORT
    always @(posedge clk)
        if (mem_valid && mem_ready && mem_addr[31:2] == code_addr) assume (mem_rdata == code_word);
`else
    always @(posedge clk) if (imem_addr[31:2] == code_addr) assume (imem_rdata == code_word);
`endif
    always @(posedge clk) begin
        if (!rst && ret.valid && ret.pc[31:2] == code_addr) begin
            a_fetch: assert (ret.insn == code_word);
        end
    end

    // ───────────────── ⑤ 存储器：写进去的字节，之后读得出来 ─────────────────
    // 求解器任选一个字节的地址来盯。bus_byte：照总线上真正发生的读写，存储器里现在是什么；
    // arch_byte：照退休的存数指令，程序认为那里应当是什么。取数指令读到的必须是后者
    (* anyconst *) logic [31:0] byte_addr;
    (* anyconst *) logic [7:0]  byte_init;
    logic [7:0]  bus_byte, arch_byte;
    logic        bus_write, bus_read;
    logic [31:0] bus_wdata, bus_rdata;
    logic [4:0]  bus_lane;                  // 这个字节在 32 位数据里从第几位开始
    assign bus_lane = {byte_addr[1:0], 3'b000};
`ifdef ONE_PORT
    logic bus_hit;                          // 这个周期，总线在访问它所在的那个字
    assign bus_hit   = mem_valid && mem_ready && mem_addr[31:2] == byte_addr[31:2];
    assign bus_write = bus_hit && mem_wstrb[byte_addr[1:0]];
    assign bus_read  = bus_hit && mem_wstrb == 4'b0000;
    assign bus_wdata = mem_wdata >> bus_lane;
    assign bus_rdata = mem_rdata >> bus_lane;
    always @(posedge clk) assume (code_addr != byte_addr[31:2]);    // 两个盯的地方错开，各管各的
`else
    assign bus_write = dmem_addr[31:2] == byte_addr[31:2] && dmem_wstrb[byte_addr[1:0]];
    assign bus_read  = dmem_addr[31:2] == byte_addr[31:2] && dmem_re;
    assign bus_wdata = dmem_wdata >> bus_lane;
    assign bus_rdata = dmem_rdata >> bus_lane;
`endif
    always_ff @(posedge clk) begin
        if (rst)            bus_byte <= byte_init;
        else if (bus_write) bus_byte <= bus_wdata[7:0];
    end
    always @(posedge clk) if (!rst && bus_read) assume (bus_rdata[7:0] == bus_byte);

    logic [31:0] dist;                      // 被盯的字节离访存地址多远：0 – 3 就在这次访问之内
    logic        hit_r, hit_w;
    logic [31:0] ret_wbyte, ret_rbyte;
    assign dist      = byte_addr - ret.mem_addr;
    assign hit_w     = ret.valid && !ret.trap && dist < 32'd4 && ret.mem_wmask[dist[1:0]];
    assign hit_r     = ret.valid && !ret.trap && dist < 32'd4 && ret.mem_rmask[dist[1:0]];
    assign ret_wbyte = ret.mem_wdata >> {dist[1:0], 3'b000};
    assign ret_rbyte = ret.mem_rdata >> {dist[1:0], 3'b000};
    always_ff @(posedge clk) begin
        if (rst)        arch_byte <= byte_init;
        else if (hit_w) arch_byte <= ret_wbyte[7:0];
    end
    always @(posedge clk) begin
        if (!rst && hit_r) begin
            a_load: assert (ret_rbyte[7:0] == arch_byte);
        end
    end

`ifdef ONE_PORT
    // ───────────────── ⑥ 握手的规矩：请求发出去了，没等到应答之前不许变 ─────────────────
    logic        p_wait = 1'b0;
    logic [67:0] p_req;
    always_ff @(posedge clk) begin
        p_wait <= !rst && mem_valid && !mem_ready;
        p_req  <= {mem_addr, mem_wdata, mem_wstrb};
    end
    always @(posedge clk) begin
        if (!rst && p_wait) begin
            a_hold: assert (mem_valid && mem_addr == p_req[67:36] && mem_wstrb == p_req[3:0]
                            && (mem_wstrb == 4'b0000 || mem_wdata == p_req[35:4]));
        end
    end
`endif

`ifdef MAXGAP
    // ───────────────── ⑦ 不许停住：没有停机，也没有报非法，中间最多空 MAXGAP 个周期，就得再退休一条 ─────────────────
    // 上面每一组说的都是“退休的这一条对不对”。一条都不退休的处理器，什么都不违反；这一组专门管它
    logic [4:0] idle = 5'd0;                // 已经空了几个周期
    logic       over = 1'b0;
    logic       waiting;                    // 在等存储器：不算处理器的错
`ifdef ONE_PORT
    assign waiting = mem_valid && !mem_ready;
`else
    assign waiting = 1'b0;
`endif
    always_ff @(posedge clk) begin
        if (rst) {idle, over} <= '0;
        else begin
            idle <= ret.valid ? 5'd0 : waiting ? idle : idle + 5'd1;
            over <= over || halt || illegal;
        end
    end
    always @(posedge clk) begin
        if (!rst && !over && !illegal) begin
            a_alive: assert (ret.valid || waiting || idle < `MAXGAP);
        end
    end
`endif

    // ── 覆盖：确认这个环境真的能走到这些情形 ──
    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            c_branch_taken: cover (ret.insn[6:0] == 7'b1100011 && ret.next_pc != ret.pc + 32'd4);
            c_store_load:   cover (hit_r && arch_byte != byte_init);
            c_reg:          cover (seen && ret.rs1 == watch && ret.rs2 == watch);
        end
    end
endmodule
