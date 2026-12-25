// 单周期 RV32I 处理器，访存地址另用一个加法器，不再穿过 ALU。
// 存储器在外面：取指口和访存口都是“给地址，当个周期读到数据”；写在时钟沿生效。
module core_single #(
    parameter logic [31:0] RESET_PC = 32'h0000_0000      // 复位之后从哪个地址开始取指
) (
    input  logic        clk,
    input  logic        rst,
    // 取指口
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    // 访存口
    output logic [31:0] dmem_addr,
    output logic        dmem_re,       // 这个周期要读
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,    // 这个周期要写哪几个字节，全 0 就是不写
    input  logic [31:0] dmem_rdata,
    // 状态
    output logic        halt,          // 执行到了 ebreak
    output logic        illegal,       // 遇到了不认识的指令
    // 退休口：这个周期执行完的指令读了什么、写了什么（只给测试台看）
    output rv_pkg::retire_t ret
);
    // ───────────────────────── ① 取指 ─────────────────────────
    logic [31:0] pc, pc_next, pc_plus4, insn;

    always_ff @(posedge clk) begin
        if (rst) pc <= RESET_PC;
        else     pc <= pc_next;
    end

    assign imem_addr = pc;
    assign insn      = imem_rdata;
    assign pc_plus4  = pc + 32'd4;

    // ───────────────────────── ② 译码、读寄存器 ─────────────────────────
    // 三个寄存器编号和 funct3 在指令里的位置是固定的，不必等译码器
    logic [4:0] rd, rs1, rs2;
    logic [2:0] funct3;
    assign rd     = insn[11:7];
    assign funct3 = insn[14:12];
    assign rs1    = insn[19:15];
    assign rs2    = insn[24:20];

    rv_pkg::ctrl_t ctrl;
    logic [31:0]   imm, rs1_data, rs2_data, wb_data;
    logic          stop, reg_we;

    decoder u_dec (.insn, .ctrl, .imm);

    assign stop   = ctrl.halt || ctrl.illegal || rst;   // 这几种情况都停在原地，什么也不写
    assign reg_we = ctrl.reg_we && !stop;

    regfile u_regs (
        .clk,
        .we     (reg_we),
        .waddr  (rd),
        .wdata  (wb_data),
        .raddr1 (rs1), .rdata1 (rs1_data),
        .raddr2 (rs2), .rdata2 (rs2_data)
    );

    // ───────────────────────── ③ 执行 ─────────────────────────
    logic [31:0] alu_a, alu_b, alu_y;

    assign alu_a = (ctrl.a_sel == rv_pkg::A_PC)   ? pc    :
                   (ctrl.a_sel == rv_pkg::A_ZERO) ? 32'd0 : rs1_data;
    assign alu_b = (ctrl.b_sel == rv_pkg::B_IMM)  ? imm   : rs2_data;

    alu u_alu (.a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(ctrl.alu_op)), .y (alu_y));

    // 分支比较器：ALU 这时正忙着算跳转目标，比较另用一组电路
    logic eq, lt, ltu, cond, take;
    assign eq  = (rs1_data == rs2_data);
    assign lt  = ($signed(rs1_data) < $signed(rs2_data));
    assign ltu = (rs1_data < rs2_data);

    always_comb begin
        case (funct3)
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
    assign pc_next = stop ? pc :
                     take ? {alu_y[31:1], alu_y[0] && !ctrl.jalr} : pc_plus4;

    // ───────────────────────── ④ 访存 ─────────────────────────
    logic [31:0] load_data, mem_addr;
    assign mem_addr = rs1_data + imm;        // 不必等 ALU 选好输入、选好结果

    lsu u_lsu (
        .offset     (mem_addr[1:0]),
        .funct3     (funct3),
        .we         (ctrl.mem_we && !stop),
        .store_data (rs2_data),
        .wstrb      (dmem_wstrb),
        .wdata      (dmem_wdata),
        .rdata      (dmem_rdata),
        .load_data
    );
    assign dmem_addr = {mem_addr[31:2], 2'b00};
    assign dmem_re   = ctrl.mem_re && !stop;

    // ───────────────────────── ⑤ 写回 ─────────────────────────
    assign wb_data = (ctrl.wb_sel == rv_pkg::WB_MEM) ? load_data :
                     (ctrl.wb_sel == rv_pkg::WB_PC4) ? pc_plus4  : alu_y;

    assign halt    = ctrl.halt && !rst;
    assign illegal = ctrl.illegal && !rst;

    // ───────────────────────── 退休口 ─────────────────────────
    // 单周期处理器里，这些值在同一个周期全都现成，接出来就行。只为验证服务，综合时没人接就会被整个删掉
    logic        load, store;
    logic [3:0]  size;                   // 访存的宽度：1、2 或 4 个字节
    logic [31:0] size_bits;              // 同样的意思，按位展开

    assign load      = ctrl.mem_re && !stop;
    assign store     = ctrl.mem_we && !stop;
    assign size      = (funct3[1:0] == 2'b00) ? 4'b0001 :
                       (funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign size_bits = {{8{size[3]}}, {8{size[2]}}, {8{size[1]}}, {8{size[0]}}};

    assign ret.valid     = !rst && !ctrl.illegal;
    assign ret.pc        = pc;
    assign ret.insn      = insn;
    assign ret.next_pc   = pc_next;
    assign ret.rs1       = ctrl.uses_rs1 ? rs1 : 5'd0;
    assign ret.rs1_data  = ctrl.uses_rs1 ? rs1_data : 32'd0;
    assign ret.rs2       = ctrl.uses_rs2 ? rs2 : 5'd0;
    assign ret.rs2_data  = ctrl.uses_rs2 ? rs2_data : 32'd0;
    assign ret.rd        = reg_we ? rd : 5'd0;
    assign ret.rd_data   = (reg_we && rd != 5'd0) ? wb_data : 32'd0;  // 写 x0 等于没写
    assign ret.mem_addr  = (load || store) ? mem_addr : 32'd0;
    assign ret.mem_rmask = load  ? size : 4'b0000;
    assign ret.mem_wmask = store ? size : 4'b0000;
    assign ret.mem_rdata = load  ? (dmem_rdata >> {mem_addr[1:0], 3'b000}) & size_bits : 32'd0;
    assign ret.mem_wdata = store ? rs2_data & size_bits : 32'd0;
    assign ret.trap      = 1'b0;                                       // 还没有 trap 机制
    assign ret.intr      = 1'b0;
    assign ret.cause     = 32'd0;
endmodule
