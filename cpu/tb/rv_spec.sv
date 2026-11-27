// 指令的规范：给出一条指令和它读到的值，照指令集手册算出它“应该”产生的全部效果。纯组合逻辑。
// 故意用和处理器不同的写法：这里按整条指令的位模式逐条匹配，不分 opcode / 控制信号 / 数据通路，
// 免得规范和设计在同一个地方犯同一个错。
module rv_spec (
    input  logic [31:0] pc,
    input  logic [31:0] insn,
    input  logic [31:0] rs1_data,
    input  logic [31:0] rs2_data,
    input  logic [31:0] mem_rdata,      // 取数指令读到的数据（已移到最低位）
    output logic        legal,          // 是一条 RV32I 指令
    output logic        halt,           // ebreak
    output logic        uses_rs1,
    output logic        uses_rs2,
    output logic [4:0]  rd,             // 写哪个寄存器（0 = 不写）
    output logic [31:0] rd_data,
    output logic [31:0] next_pc,
    output logic [31:0] mem_addr,
    output logic [3:0]  mem_rmask,
    output logic [3:0]  mem_wmask,
    output logic [31:0] mem_wdata
);
    logic [31:0] imm_i, imm_s, imm_b, imm_u, imm_j, pc4, value;
    logic [4:0]  shamt, sh2;
    logic        writes, lt, ltu;

    assign imm_i = {{20{insn[31]}}, insn[31:20]};
    assign imm_s = {{20{insn[31]}}, insn[31:25], insn[11:7]};
    assign imm_b = {{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'b0};
    assign imm_u = {insn[31:12], 12'b0};
    assign imm_j = {{11{insn[31]}}, insn[31], insn[19:12], insn[20], insn[30:21], 1'b0};
    assign pc4   = pc + 32'd4;
    assign shamt = insn[24:20];
    assign sh2   = rs2_data[4:0];
    assign lt    = $signed(rs1_data) < $signed(rs2_data);
    assign ltu   = rs1_data < rs2_data;

    always_comb begin
        legal = 1'b1; halt = 1'b0; uses_rs1 = 1'b0; uses_rs2 = 1'b0; writes = 1'b0;
        value = 32'd0; next_pc = pc4; mem_addr = 32'd0; mem_rmask = 4'b0000; mem_wmask = 4'b0000; mem_wdata = 32'd0;
        casez (insn)
            // ── 大常数与跳转 ──
            32'b????????????????????_?????_0110111: begin writes = 1'b1; value = imm_u; end                                  // lui
            32'b????????????????????_?????_0010111: begin writes = 1'b1; value = pc + imm_u; end                             // auipc
            32'b????????????????????_?????_1101111: begin writes = 1'b1; value = pc4; next_pc = pc + imm_j; end              // jal
            32'b????????????_?????_000_?????_1100111: begin                                                                  // jalr
                writes = 1'b1; uses_rs1 = 1'b1; value = pc4; next_pc = (rs1_data + imm_i) & 32'hFFFF_FFFE;
            end
            // ── 条件分支 ──
            32'b???????_?????_?????_000_?????_1100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; if (rs1_data == rs2_data) next_pc = pc + imm_b; end   // beq
            32'b???????_?????_?????_001_?????_1100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; if (rs1_data != rs2_data) next_pc = pc + imm_b; end   // bne
            32'b???????_?????_?????_100_?????_1100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; if (lt)   next_pc = pc + imm_b; end                   // blt
            32'b???????_?????_?????_101_?????_1100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; if (!lt)  next_pc = pc + imm_b; end                   // bge
            32'b???????_?????_?????_110_?????_1100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; if (ltu)  next_pc = pc + imm_b; end                   // bltu
            32'b???????_?????_?????_111_?????_1100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; if (!ltu) next_pc = pc + imm_b; end                   // bgeu
            // ── 取数 ──
            32'b????????????_?????_000_?????_0000011: begin writes = 1'b1; uses_rs1 = 1'b1; mem_rmask = 4'b0001; value = {{24{mem_rdata[7]}}, mem_rdata[7:0]}; end     // lb
            32'b????????????_?????_001_?????_0000011: begin writes = 1'b1; uses_rs1 = 1'b1; mem_rmask = 4'b0011; value = {{16{mem_rdata[15]}}, mem_rdata[15:0]}; end   // lh
            32'b????????????_?????_010_?????_0000011: begin writes = 1'b1; uses_rs1 = 1'b1; mem_rmask = 4'b1111; value = mem_rdata; end                                // lw
            32'b????????????_?????_100_?????_0000011: begin writes = 1'b1; uses_rs1 = 1'b1; mem_rmask = 4'b0001; value = {24'b0, mem_rdata[7:0]}; end                  // lbu
            32'b????????????_?????_101_?????_0000011: begin writes = 1'b1; uses_rs1 = 1'b1; mem_rmask = 4'b0011; value = {16'b0, mem_rdata[15:0]}; end                 // lhu
            // ── 存数 ──
            32'b???????_?????_?????_000_?????_0100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; mem_wmask = 4'b0001; mem_wdata = {24'b0, rs2_data[7:0]}; end            // sb
            32'b???????_?????_?????_001_?????_0100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; mem_wmask = 4'b0011; mem_wdata = {16'b0, rs2_data[15:0]}; end           // sh
            32'b???????_?????_?????_010_?????_0100011: begin uses_rs1 = 1'b1; uses_rs2 = 1'b1; mem_wmask = 4'b1111; mem_wdata = rs2_data; end                          // sw
            // ── 立即数运算 ──
            32'b????????????_?????_000_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = rs1_data + imm_i; end                                // addi
            32'b????????????_?????_010_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = {31'b0, $signed(rs1_data) < $signed(imm_i)}; end     // slti
            32'b????????????_?????_011_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = {31'b0, rs1_data < imm_i}; end                       // sltiu
            32'b????????????_?????_100_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = rs1_data ^ imm_i; end                                // xori
            32'b????????????_?????_110_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = rs1_data | imm_i; end                                // ori
            32'b????????????_?????_111_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = rs1_data & imm_i; end                                // andi
            32'b0000000_?????_?????_001_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = rs1_data << shamt; end                              // slli
            32'b0000000_?????_?????_101_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = rs1_data >> shamt; end                              // srli
            32'b0100000_?????_?????_101_?????_0010011: begin writes = 1'b1; uses_rs1 = 1'b1; value = $signed(rs1_data) >>> shamt; end                    // srai
            // ── 寄存器运算 ──
            32'b0000000_?????_?????_000_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = rs1_data + rs2_data; end           // add
            32'b0100000_?????_?????_000_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = rs1_data - rs2_data; end           // sub
            32'b0000000_?????_?????_001_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = rs1_data << sh2; end               // sll
            32'b0000000_?????_?????_010_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = {31'b0, lt}; end                   // slt
            32'b0000000_?????_?????_011_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = {31'b0, ltu}; end                  // sltu
            32'b0000000_?????_?????_100_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = rs1_data ^ rs2_data; end           // xor
            32'b0000000_?????_?????_101_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = rs1_data >> sh2; end               // srl
            32'b0100000_?????_?????_101_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = $signed(rs1_data) >>> sh2; end     // sra
            32'b0000000_?????_?????_110_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = rs1_data | rs2_data; end           // or
            32'b0000000_?????_?????_111_?????_0110011: begin writes = 1'b1; uses_rs1 = 1'b1; uses_rs2 = 1'b1; value = rs1_data & rs2_data; end           // and
            // ── 其他 ──
            32'b????????????_?????_000_?????_0001111: begin end                                                                                          // fence：空操作
            32'b000000000001_00000_000_00000_1110011: begin halt = 1'b1; next_pc = pc; end                                                               // ebreak：停机
            default: legal = 1'b0;
        endcase
        // 访存地址：取数用 I 型立即数，存数用 S 型
        if (mem_rmask != 4'b0000) mem_addr = rs1_data + imm_i;
        if (mem_wmask != 4'b0000) mem_addr = rs1_data + imm_s;
        // 写 x0 等于没写
        if (writes && insn[11:7] != 5'd0) begin rd = insn[11:7]; rd_data = value; end
        else                              begin rd = 5'd0;       rd_data = 32'd0; end
    end
endmodule
