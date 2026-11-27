// 错误 A：MEM、WB 两级都能转发时，选了旧的（WB 级）而不是新的（MEM 级）
// （由 rv32_pipe.sv 改一处得到：assign ex_rs1_data = fwd1_mem ? ex_mem.result : fwd1_wb ? mem_wb.wb_data : id_ex.rs1_data;  →  assign ex_rs1_data = fwd1_wb ? mem_wb.wb_data : fwd1_mem ? ex_mem.result : id_ex.rs1_data;）
// 五级流水的 RV32I 处理器：取指 IF → 译码 ID → 执行 EX → 访存 MEM → 写回 WB。
// 对外的端口和单周期的 rv32_single 完全相同。
//
// 三个开关分别打开处理“冒险”的三种手段，全关时是一条“朴素”的流水线（第 12 章），全开才是完整的处理器（第 13 章）：
//   FORWARD  转发：需要的值还没写回寄存器堆时，直接从后面的级间寄存器里取
//   STALL    停顿：取数指令的下一条就要用它的结果时，让后一条等一拍
//   FLUSH    冲刷：分支成立或跳转时，作废已经取进来的后两条指令
`ifndef PIPE_FORWARD
`define PIPE_FORWARD 1
`endif
`ifndef PIPE_STALL
`define PIPE_STALL 1
`endif
`ifndef PIPE_FLUSH
`define PIPE_FLUSH 1
`endif
module rv32_pipe #(
    parameter bit FORWARD = `PIPE_FORWARD,
    parameter bit STALL   = `PIPE_STALL,
    parameter bit FLUSH   = `PIPE_FLUSH
) (
    input  logic        clk,
    input  logic        rst,
    // 取指口
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    // 访存口
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    // 状态
    output logic        halt,
    output logic        illegal,
    // 退休口
    output rv_pkg::retire_t ret
);
    // ───────────────────────── 四组级间寄存器 ─────────────────────────
    // 每一组都带着 valid：为 0 表示这一级现在是个“气泡”，里面没有指令
    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;
        logic [31:0]     insn;
    } if_id_t;

    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;
        logic [31:0]     insn;
        rv_pkg::ctrl_t   ctrl;        // 译码器给出的控制信号，跟着指令一起往后走
        logic [31:0]     imm;
        logic [31:0]     rs1_data;    // 在 ID 级从寄存器堆读到的值
        logic [31:0]     rs2_data;
        logic            uses_rs1;
        logic            uses_rs2;
    } id_ex_t;

    typedef struct packed {
        logic            valid;
        rv_pkg::ctrl_t   ctrl;
        logic [4:0]      rd;
        logic [2:0]      funct3;
        logic [31:0]     result;      // ALU 的结果；对 jal / jalr 是返回地址 PC + 4
        logic [31:0]     store_data;  // 存数指令要写的数据
        rv_pkg::retire_t ret;         // 退休记录，边走边填（仅供验证）
    } ex_mem_t;

    typedef struct packed {
        logic            valid;
        rv_pkg::ctrl_t   ctrl;
        logic [4:0]      rd;
        logic [31:0]     wb_data;     // 要写回寄存器堆的值
        rv_pkg::retire_t ret;
    } mem_wb_t;

    if_id_t  if_id;
    id_ex_t  id_ex;
    ex_mem_t ex_mem;
    mem_wb_t mem_wb;

    // 冒险处理用到的三个信号，定义在后面
    logic        stall;               // ID 级的指令要等一拍：PC 和 IF/ID 保持不动，往 EX 送一个气泡
    logic        kill;                // 作废 IF、ID 两级里的指令
    logic        redirect;            // EX 级决定改变 PC
    logic [31:0] target;

    // ───────────────────────── IF：取指 ─────────────────────────
    logic [31:0] pc;
    logic        stopped;             // 已经遇到 ebreak：不再取新的指令

    always_ff @(posedge clk) begin
        if (rst)                      pc <= 32'd0;
        else if (redirect)            pc <= target;
        else if (!stall && !stopped)  pc <= pc + 32'd4;
    end
    assign imem_addr = pc;

    always_ff @(posedge clk) begin
        if (rst || kill) begin
            if_id <= '0;
        end else if (!stall) begin
            if_id.valid <= !stopped;
            if_id.pc    <= pc;
            if_id.insn  <= imem_rdata;
        end
    end

    // ───────────────────────── ID：译码、读寄存器 ─────────────────────────
    rv_pkg::ctrl_t id_ctrl;
    logic [31:0]   id_imm, id_rs1_data, id_rs2_data;
    logic [4:0]    id_rs1, id_rs2;
    logic          id_uses_rs1, id_uses_rs2;

    decoder u_dec (.insn (if_id.insn), .ctrl (id_ctrl), .imm (id_imm));

    assign id_rs1      = if_id.insn[19:15];
    assign id_rs2      = if_id.insn[24:20];
    assign id_uses_rs1 = (id_ctrl.a_sel == rv_pkg::A_RS1) || id_ctrl.branch;
    assign id_uses_rs2 = (id_ctrl.b_sel == rv_pkg::B_RS2) || id_ctrl.branch || id_ctrl.mem_we;

    // 写口接在 WB 级。BYPASS：WB 正在写的寄存器，ID 这一拍读到的就是新值
    regfile #(.BYPASS(FORWARD)) u_regs (
        .clk,
        .we     (mem_wb.valid && mem_wb.ctrl.reg_we),
        .waddr  (mem_wb.rd),
        .wdata  (mem_wb.wb_data),
        .raddr1 (id_rs1), .rdata1 (id_rs1_data),
        .raddr2 (id_rs2), .rdata2 (id_rs2_data)
    );

    always_ff @(posedge clk) begin
        if (rst || kill || stall) begin
            id_ex <= '0;                                  // 气泡
        end else begin
            id_ex.valid    <= if_id.valid;
            id_ex.pc       <= if_id.pc;
            id_ex.insn     <= if_id.insn;
            id_ex.ctrl     <= id_ctrl;
            id_ex.imm      <= id_imm;
            id_ex.rs1_data <= id_rs1_data;
            id_ex.rs2_data <= id_rs2_data;
            id_ex.uses_rs1 <= id_uses_rs1;
            id_ex.uses_rs2 <= id_uses_rs2;
        end
    end

    // ───────────────────────── EX：执行 ─────────────────────────
    logic [4:0]  ex_rs1, ex_rs2;
    logic [2:0]  ex_funct3;
    logic [31:0] ex_rs1_data, ex_rs2_data;     // 经过转发之后，这条指令真正用的操作数
    logic [31:0] alu_a, alu_b, alu_y, ex_pc4;

    assign ex_rs1    = id_ex.insn[19:15];
    assign ex_rs2    = id_ex.insn[24:20];
    assign ex_funct3 = id_ex.insn[14:12];
    assign ex_pc4    = id_ex.pc + 32'd4;

    // 转发：离得最近的生产者优先。MEM 级的结果比 WB 级的新
    logic fwd1_mem, fwd1_wb, fwd2_mem, fwd2_wb;
    assign fwd1_mem = FORWARD && ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == ex_rs1;
    assign fwd1_wb  = FORWARD && mem_wb.valid && mem_wb.ctrl.reg_we && mem_wb.rd != 5'd0 && mem_wb.rd == ex_rs1;
    assign fwd2_mem = FORWARD && ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0 && ex_mem.rd == ex_rs2;
    assign fwd2_wb  = FORWARD && mem_wb.valid && mem_wb.ctrl.reg_we && mem_wb.rd != 5'd0 && mem_wb.rd == ex_rs2;

    assign ex_rs1_data = fwd1_wb ? mem_wb.wb_data : fwd1_mem ? ex_mem.result : id_ex.rs1_data;
    assign ex_rs2_data = fwd2_mem ? ex_mem.result : fwd2_wb ? mem_wb.wb_data : id_ex.rs2_data;

    always_comb begin
        case (id_ex.ctrl.a_sel)
            rv_pkg::A_PC:   alu_a = id_ex.pc;
            rv_pkg::A_ZERO: alu_a = 32'd0;
            default:        alu_a = ex_rs1_data;
        endcase
    end
    assign alu_b = (id_ex.ctrl.b_sel == rv_pkg::B_IMM) ? id_ex.imm : ex_rs2_data;

    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(id_ex.ctrl.alu_op)), .y (alu_y));

    logic eq, lt, ltu, cond, ex_stop;
    assign eq  = (ex_rs1_data == ex_rs2_data);
    assign lt  = ($signed(ex_rs1_data) < $signed(ex_rs2_data));
    assign ltu = (ex_rs1_data < ex_rs2_data);

    always_comb begin
        case (ex_funct3)
            3'b000:  cond = eq;
            3'b001:  cond = !eq;
            3'b100:  cond = lt;
            3'b101:  cond = !lt;
            3'b110:  cond = ltu;
            default: cond = !ltu;
        endcase
    end

    // 分支和跳转在 EX 级才见分晓：这时后面已经跟进来两条指令了
    assign redirect = id_ex.valid && (id_ex.ctrl.jump || (id_ex.ctrl.branch && cond));
    assign target   = {alu_y[31:1], alu_y[0] && !id_ex.ctrl.jalr};
    assign ex_stop  = id_ex.valid && (id_ex.ctrl.halt || id_ex.ctrl.illegal);

    always_ff @(posedge clk) begin
        if (rst)          stopped <= 1'b0;
        else if (ex_stop) stopped <= 1'b1;
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            ex_mem <= '0;
        end else begin
            ex_mem.valid      <= id_ex.valid;
            ex_mem.ctrl       <= id_ex.ctrl;
            ex_mem.rd         <= id_ex.insn[11:7];
            ex_mem.funct3     <= ex_funct3;
            ex_mem.result     <= (id_ex.ctrl.wb_sel == rv_pkg::WB_PC4) ? ex_pc4 : alu_y;
            ex_mem.store_data <= ex_rs2_data;
            // 退休记录的前一半
            ex_mem.ret          <= '0;
            ex_mem.ret.pc       <= id_ex.pc;
            ex_mem.ret.insn     <= id_ex.insn;
            ex_mem.ret.next_pc  <= ex_stop ? id_ex.pc : redirect ? target : ex_pc4;
            ex_mem.ret.rs1      <= id_ex.uses_rs1 ? ex_rs1 : 5'd0;
            ex_mem.ret.rs1_data <= id_ex.uses_rs1 ? ex_rs1_data : 32'd0;
            ex_mem.ret.rs2      <= id_ex.uses_rs2 ? ex_rs2 : 5'd0;
            ex_mem.ret.rs2_data <= id_ex.uses_rs2 ? ex_rs2_data : 32'd0;
        end
    end

    // ───────────────────────── MEM：访存 ─────────────────────────
    logic [31:0] load_data, mem_wb_data, data_mask;
    logic [3:0]  size_mask;
    logic        mem_load, mem_store;

    assign mem_load  = ex_mem.valid && ex_mem.ctrl.mem_re;
    assign mem_store = ex_mem.valid && ex_mem.ctrl.mem_we;

    lsu u_lsu (
        .offset     (ex_mem.result[1:0]),
        .funct3     (ex_mem.funct3),
        .we         (mem_store),
        .store_data (ex_mem.store_data),
        .wstrb      (dmem_wstrb),
        .wdata      (dmem_wdata),
        .rdata      (dmem_rdata),
        .load_data
    );
    assign dmem_addr   = {ex_mem.result[31:2], 2'b00};
    assign dmem_re     = mem_load;
    assign mem_wb_data = (ex_mem.ctrl.wb_sel == rv_pkg::WB_MEM) ? load_data : ex_mem.result;

    assign size_mask = (ex_mem.funct3[1:0] == 2'b00) ? 4'b0001 : (ex_mem.funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign data_mask = {{8{size_mask[3]}}, {8{size_mask[2]}}, {8{size_mask[1]}}, {8{size_mask[0]}}};

    always_ff @(posedge clk) begin
        if (rst) begin
            mem_wb <= '0;
        end else begin
            mem_wb.valid   <= ex_mem.valid;
            mem_wb.ctrl    <= ex_mem.ctrl;
            mem_wb.rd      <= ex_mem.rd;
            mem_wb.wb_data <= mem_wb_data;
            // 退休记录的后一半
            mem_wb.ret <= ex_mem.ret;
            if (ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0) begin
                mem_wb.ret.rd      <= ex_mem.rd;
                mem_wb.ret.rd_data <= mem_wb_data;
            end
            if (mem_load) begin
                mem_wb.ret.mem_addr  <= ex_mem.result;
                mem_wb.ret.mem_rmask <= size_mask;
                mem_wb.ret.mem_rdata <= (dmem_rdata >> {ex_mem.result[1:0], 3'b000}) & data_mask;
            end
            if (mem_store) begin
                mem_wb.ret.mem_addr  <= ex_mem.result;
                mem_wb.ret.mem_wmask <= size_mask;
                mem_wb.ret.mem_wdata <= ex_mem.store_data & data_mask;
            end
        end
    end

    // ───────────────────────── WB：写回 ─────────────────────────
    // 寄存器堆的写口在上面 ID 级的例化里。指令走到这里，才算“执行完”
    assign halt    = mem_wb.valid && mem_wb.ctrl.halt;
    assign illegal = mem_wb.valid && mem_wb.ctrl.illegal;

    always_comb begin
        ret       = mem_wb.ret;
        ret.valid = mem_wb.valid && !mem_wb.ctrl.illegal;
    end

    // ───────────────────────── 冒险处理 ─────────────────────────
    // 停顿：EX 级是一条取数指令，而 ID 级的指令马上要用它的结果。数据要到 MEM 级末尾才有，转发来不及
    logic load_use;
    assign load_use = id_ex.valid && id_ex.ctrl.mem_re && id_ex.insn[11:7] != 5'd0
                      && ((id_uses_rs1 && id_rs1 == id_ex.insn[11:7]) || (id_uses_rs2 && id_rs2 == id_ex.insn[11:7]));
    assign stall    = STALL && if_id.valid && load_use;

    // 冲刷：EX 级改了 PC，IF、ID 两级里的是顺着错误方向取进来的指令。遇到 ebreak 也一样：它后面的不该执行
    assign kill     = (FLUSH && redirect) || ex_stop;
endmodule
