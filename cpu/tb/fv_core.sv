// 处理器的形式验证环境。指令和存储器的内容都是模块的输入：由求解器任意取值。
// 检查的全是退休口 ret 上看得到的东西，所以换一个处理器（-DCORE=…）不用改这个文件。
`ifndef CORE
`define CORE rv32_single
`endif
module fv_core (
    input logic        clk,
    input logic        rst,
    input logic [31:0] imem_rdata,          // 取到的指令：任意 32 位
`ifdef PIPE_TRAPS
    input logic        irq_timer,           // 中断请求：任意时刻来
`endif
    input logic [31:0] dmem_rdata           // 读到的数据：任意 32 位
);
    logic [31:0]     imem_addr, dmem_addr, dmem_wdata;
    logic [3:0]      dmem_wstrb;
    logic            dmem_re, halt, illegal;
    rv_pkg::retire_t ret;

    `CORE dut (.*);

    // 从复位开始
    logic started = 1'b0;
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // ── ① 每一条退休的指令，效果都和规范一致 ──
    logic        s_legal, s_halt, s_uses_rs1, s_uses_rs2;
    logic [4:0]  s_rd;
    logic [31:0] s_rd_data, s_next_pc, s_mem_addr, s_mem_wdata;
    logic [3:0]  s_mem_rmask, s_mem_wmask;

    rv_spec spec (
        .pc (ret.pc), .insn (ret.insn), .rs1_data (ret.rs1_data), .rs2_data (ret.rs2_data), .mem_rdata (ret.mem_rdata),
        .legal (s_legal), .halt (s_halt), .uses_rs1 (s_uses_rs1), .uses_rs2 (s_uses_rs2), .rd (s_rd), .rd_data (s_rd_data),
        .next_pc (s_next_pc), .mem_addr (s_mem_addr), .mem_rmask (s_mem_rmask), .mem_wmask (s_mem_wmask), .mem_wdata (s_mem_wdata)
    );

    // 前提：本课程的处理器不支持“未对齐”的访存（半字的地址要是 2 的倍数，字的地址要是 4 的倍数）。
    // 用 assume 把这个前提明明白白写下来，求解器就只考虑对齐的访问。编译时加 -DMISALIGNED 可以去掉它。
`ifndef MISALIGNED
    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            assume (!(s_mem_rmask[1] || s_mem_wmask[1]) || s_mem_addr[0] == 1'b0);
            assume (!(s_mem_rmask[3] || s_mem_wmask[3]) || s_mem_addr[1:0] == 2'b00);
        end
    end
`endif

    always @(posedge clk) begin
        if (!rst && ret.valid && !ret.trap) begin
            a_legal:   assert (s_legal);                                             // 非法指令不该“执行完”
            a_rd:      assert (ret.rd == s_rd && ret.rd_data == s_rd_data);          // 写哪个寄存器、写什么
            a_next_pc: assert (ret.next_pc == s_next_pc);                            // 接下来去哪里
            a_mem:     assert (ret.mem_rmask == s_mem_rmask && ret.mem_wmask == s_mem_wmask
                               && ((s_mem_rmask | s_mem_wmask) == 4'b0000 || ret.mem_addr == s_mem_addr)
                               && (s_mem_wmask == 4'b0000 || ret.mem_wdata == s_mem_wdata));
            a_rs1:     assert (!s_uses_rs1 || ret.rs1 == ret.insn[19:15]);           // 规范说要读的寄存器，确实读了
            a_rs2:     assert (!s_uses_rs2 || ret.rs2 == ret.insn[24:20]);
            a_x0:      assert ((ret.rs1 != 5'd0 || ret.rs1_data == 32'd0) && (ret.rs2 != 5'd0 || ret.rs2_data == 32'd0));
            a_halt:    assert (halt == s_halt);
        end
        if (!rst) begin
            a_illegal: assert (!illegal || !s_legal);                                // 只有规范之外的指令才报非法
        end
    end

`ifdef PIPE_TRAPS
    // 带陷入的核（第 14 章）：未对齐的访存它自己会报例外，上面那条“地址对齐”的前提不再需要（编译时带 -DMISALIGNED）。
    // 换成另一条：本环境不取 CSR、ecall、mret 这些 SYSTEM 指令（ebreak 除外），因为规范里还没有写它们。
    // 于是中断开关始终关着，mtvec 始终是 0。
    always @(posedge clk) assume (imem_rdata[6:0] != 7'b1110011 || imem_rdata == 32'h0010_0073);

    // ── 该陷入的陷入，不该陷入的不陷入；陷入的指令不留下任何痕迹 ──
    logic mis_mem, mis_pc;
    assign mis_mem = ((s_mem_rmask[1] || s_mem_wmask[1]) && s_mem_addr[0])
                     || ((s_mem_rmask[3] || s_mem_wmask[3]) && s_mem_addr[1:0] != 2'b00);
    assign mis_pc  = s_legal && s_next_pc[1:0] != 2'b00;
    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            a_trap: assert (ret.trap == (!s_legal || mis_mem || mis_pc));
            if (ret.trap) begin
                a_trap_clean: assert (ret.rd == 5'd0 && ret.mem_wmask == 4'b0000 && ret.mem_rmask == 4'b0000);
                a_trap_pc:    assert (ret.next_pc == 32'd0);                  // 去 mtvec
            end
            a_no_intr: assert (!ret.intr);                                    // 中断开关关着，就不该响应中断
            c_trap_mem:     cover (ret.trap && mis_mem);                      // 确认这些陷入在本环境里真的走得到
            c_trap_illegal: cover (ret.trap && !s_legal);
        end
    end
`endif

    // ── ② 指令和指令之间：PC 接得上 ──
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
        if (!rst && ret.valid && have_prev) begin
            a_pc_chain: assert (ret.pc == prev_next);
        end
    end

    // ── ③ 寄存器堆：读到的一定是最近一次写进去的值 ──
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
        if (!rst && ret.valid && seen) begin
            a_reg1: assert (ret.rs1 != watch || ret.rs1_data == shadow);
            a_reg2: assert (ret.rs2 != watch || ret.rs2_data == shadow);
        end
    end

`ifdef SAME_CYCLE_BUS
    // ── ④ 总线上真正发生的事，和退休记录对得上（访存和退休在同一拍的处理器）──
    logic [1:0]  off;
    logic [31:0] lane_mask;
    assign off       = ret.mem_addr[1:0];
    assign lane_mask = {{8{dmem_wstrb[3]}}, {8{dmem_wstrb[2]}}, {8{dmem_wstrb[1]}}, {8{dmem_wstrb[0]}}};
    always @(posedge clk) begin
        if (!rst) begin
            if (ret.valid && ret.mem_wmask != 4'b0000) begin
                a_bus_w: assert (dmem_addr == {ret.mem_addr[31:2], 2'b00} && dmem_wstrb == (ret.mem_wmask << off)
                                 && (dmem_wdata & lane_mask) == ((ret.mem_wdata << {off, 3'b000}) & lane_mask));
            end else begin
                a_bus_idle: assert (dmem_wstrb == 4'b0000);                          // 没有存数指令退休，就不许写存储器
            end
            if (ret.valid && ret.mem_rmask != 4'b0000) begin
                a_bus_r: assert (dmem_re && dmem_addr == {ret.mem_addr[31:2], 2'b00});
            end
        end
    end
`endif

    // ── 覆盖：确认这个环境真的能走到这些情形 ──
    always @(posedge clk) begin
        if (!rst && ret.valid) begin
            c_branch_taken: cover (ret.insn[6:0] == 7'b1100011 && ret.next_pc != ret.pc + 32'd4);
            c_store_load:   cover (seen && ret.rs1 == watch && ret.mem_rmask == 4'b0001);
        end
    end
endmodule
