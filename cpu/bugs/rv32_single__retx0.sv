// 错误 6：只错在退休口上（rd 是 x0 时仍然报告写了数据），处理器本身的行为没错
// （由 rv32_single.sv 改一处得到：if (reg_we && insn[11:7] != 5'd0) begin ret.rd = insn[11:7]; ret.rd_data = wb_data; end  →  if (reg_we) begin ret.rd = insn[11:7]; ret.rd_data = wb_data; end）
// 单周期 RV32I 处理器：每个时钟周期完整地执行一条指令。
// 存储器在外面：取指口和访存口都是“给地址，当拍读到数据”；写在时钟沿生效。
module rv32_single (
    input  logic        clk,
    input  logic        rst,
    // 取指口
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    // 访存口
    output logic [31:0] dmem_addr,
    output logic        dmem_re,       // 这一拍要读
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    // 状态
    output logic        halt,          // 执行到了 ebreak
    output logic        illegal,       // 遇到了不认识的指令
    // 退休口：这一拍执行完的指令读了什么、写了什么（给测试台看，第 11 章细讲）
    output rv_pkg::retire_t ret
);
    // ───────────────────────── ① 取指 ─────────────────────────
    logic [31:0] pc, pc_next, pc_plus4, insn;

    always_ff @(posedge clk) begin
        if (rst) pc <= 32'd0;
        else     pc <= pc_next;
    end

    assign imem_addr = pc;
    assign insn      = imem_rdata;
    assign pc_plus4  = pc + 32'd4;

    // ───────────────────────── ② 译码、读寄存器 ─────────────────────────
    rv_pkg::ctrl_t ctrl;
    logic [31:0]   imm, rs1_data, rs2_data, wb_data;
    logic          stop, reg_we;

    decoder u_dec (.insn, .ctrl, .imm);

    assign stop   = ctrl.halt || ctrl.illegal;          // 这两种情况都停在原地，什么也不写
    assign reg_we = ctrl.reg_we && !stop && !rst;

    regfile u_regs (
        .clk,
        .we     (reg_we),
        .waddr  (insn[11:7]),
        .wdata  (wb_data),
        .raddr1 (insn[19:15]), .rdata1 (rs1_data),
        .raddr2 (insn[24:20]), .rdata2 (rs2_data)
    );

    // ───────────────────────── ③ 执行 ─────────────────────────
    logic [31:0] alu_a, alu_b, alu_y;

    always_comb begin
        case (ctrl.a_sel)
            rv_pkg::A_PC:   alu_a = pc;
            rv_pkg::A_ZERO: alu_a = 32'd0;
            default:        alu_a = rs1_data;
        endcase
    end
    assign alu_b = (ctrl.b_sel == rv_pkg::B_IMM) ? imm : rs2_data;

    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(ctrl.alu_op)), .y (alu_y));

    // 分支比较器：ALU 这时正忙着算跳转目标，比较另用一组电路
    logic eq, lt, ltu, cond, take;
    assign eq  = (rs1_data == rs2_data);
    assign lt  = ($signed(rs1_data) < $signed(rs2_data));
    assign ltu = (rs1_data < rs2_data);

    always_comb begin
        case (insn[14:12])
            3'b000:  cond = eq;          // beq
            3'b001:  cond = !eq;         // bne
            3'b100:  cond = lt;          // blt
            3'b101:  cond = !lt;         // bge
            3'b110:  cond = ltu;         // bltu
            default: cond = !ltu;        // bgeu
        endcase
    end
    assign take = ctrl.jump || (ctrl.branch && cond);

    // 下一个 PC：停机时不动；要跳就去 ALU 算出的目标（jalr 的最低位清零）；否则顺序往下
    always_comb begin
        if (stop)      pc_next = pc;
        else if (take) pc_next = {alu_y[31:1], alu_y[0] && !ctrl.jalr};
        else           pc_next = pc_plus4;
    end

    // ───────────────────────── ④ 访存 ─────────────────────────
    logic [31:0] load_data;

    lsu u_lsu (
        .offset     (alu_y[1:0]),
        .funct3     (insn[14:12]),
        .we         (ctrl.mem_we && !stop && !rst),
        .store_data (rs2_data),
        .wstrb      (dmem_wstrb),
        .wdata      (dmem_wdata),
        .rdata      (dmem_rdata),
        .load_data
    );
    assign dmem_addr = {alu_y[31:2], 2'b00};
    assign dmem_re   = ctrl.mem_re && !stop && !rst;

    // ───────────────────────── ⑤ 写回 ─────────────────────────
    always_comb begin
        case (ctrl.wb_sel)
            rv_pkg::WB_MEM: wb_data = load_data;
            rv_pkg::WB_PC4: wb_data = pc_plus4;
            default:        wb_data = alu_y;
        endcase
    end

    assign halt    = ctrl.halt && !rst;
    assign illegal = ctrl.illegal && !rst;

    // ───────────────────────── 退休口 ─────────────────────────
    logic        uses_rs1, uses_rs2;
    logic [3:0]  size_mask;            // 访存的宽度：1、2 或 4 个字节
    logic [31:0] data_mask;

    assign uses_rs1  = (ctrl.a_sel == rv_pkg::A_RS1) || ctrl.branch;
    assign uses_rs2  = (ctrl.b_sel == rv_pkg::B_RS2) || ctrl.branch || ctrl.mem_we;
    assign size_mask = (insn[13:12] == 2'b00) ? 4'b0001 : (insn[13:12] == 2'b01) ? 4'b0011 : 4'b1111;
    assign data_mask = {{8{size_mask[3]}}, {8{size_mask[2]}}, {8{size_mask[1]}}, {8{size_mask[0]}}};

    always_comb begin
        ret           = '0;
        ret.valid     = !rst && !ctrl.illegal;
        ret.pc        = pc;
        ret.insn      = insn;
        ret.next_pc   = pc_next;
        if (uses_rs1) begin ret.rs1 = insn[19:15]; ret.rs1_data = rs1_data; end
        if (uses_rs2) begin ret.rs2 = insn[24:20]; ret.rs2_data = rs2_data; end
        if (reg_we) begin ret.rd = insn[11:7]; ret.rd_data = wb_data; end
        if (ctrl.mem_re && !stop) begin
            ret.mem_addr  = alu_y;
            ret.mem_rmask = size_mask;
            ret.mem_rdata = (dmem_rdata >> {alu_y[1:0], 3'b000}) & data_mask;
        end
        if (ctrl.mem_we && !stop) begin
            ret.mem_addr  = alu_y;
            ret.mem_wmask = size_mask;
            ret.mem_wdata = rs2_data & data_mask;
        end
    end
endmodule
