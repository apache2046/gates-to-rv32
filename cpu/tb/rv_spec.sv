// RV32I 的规范：给出一条指令和它读到的值，照指令集手册算出它“应该”产生的全部效果。纯组合逻辑。
// 故意用和处理器不同的写法：按整条指令的位模式逐条匹配，不分 opcode、控制信号、数据通路，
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
    // 手册里的五种立即数，以及几个短名字
    logic [31:0] imm_i, imm_s, imm_b, imm_u, imm_j, a, b, m;
    logic [4:0]  shamt;
    assign imm_i = {{20{insn[31]}}, insn[31:20]};
    assign imm_s = {{20{insn[31]}}, insn[31:25], insn[11:7]};
    assign imm_b = {{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'b0};
    assign imm_u = {insn[31:12], 12'b0};
    assign imm_j = {{11{insn[31]}}, insn[31], insn[19:12], insn[20], insn[30:21], 1'b0};
    assign shamt = insn[24:20];
    assign a = rs1_data;
    assign b = rs2_data;
    assign m = mem_rdata;

    // regs 说明这条指令用到哪几个寄存器：W 写 rd，1 读 rs1，2 读 rs2
    localparam logic [2:0] NONE = 3'b000, W = 3'b100, W1 = 3'b110, W12 = 3'b111, R12 = 3'b011;
    logic [2:0]  regs;
    logic [31:0] value;                 // 要写进 rd 的值
    logic        taken;                 // 条件分支成立

    // 有符号数的小于：两边最高位取反以后，就能按无符号数比
    function automatic logic less(input logic [31:0] x, input logic [31:0] y);
        less = {!x[31], x[30:0]} < {!y[31], y[30:0]};
    endfunction

    always_comb begin
        legal = 1'b1; halt = 1'b0; regs = NONE; value = 32'd0; taken = 1'b0;
        mem_rmask = 4'b0000; mem_wmask = 4'b0000; next_pc = pc + 32'd4;
        casez (insn)
        // ── 大常数与跳转 ──
        32'b????????????????????_?????_0110111: begin regs = W; value = imm_u; end          // lui
        32'b????????????????????_?????_0010111: begin regs = W; value = pc + imm_u; end     // auipc
        32'b????????????????????_?????_1101111: begin                                       // jal
            regs = W; value = pc + 4; next_pc = pc + imm_j;
        end
        32'b????????????_?????_000_?????_1100111: begin                                     // jalr
            regs = W1; value = pc + 4; next_pc = (a + imm_i) & 32'hFFFF_FFFE;
        end
        // ── 条件分支 ──
        32'b???????_?????_?????_000_?????_1100011: begin regs = R12; taken = (a == b); end  // beq
        32'b???????_?????_?????_001_?????_1100011: begin regs = R12; taken = (a != b); end  // bne
        32'b???????_?????_?????_100_?????_1100011: begin                                    // blt
            regs = R12; taken = less(a, b);
        end
        32'b???????_?????_?????_101_?????_1100011: begin                                    // bge
            regs = R12; taken = !less(a, b);
        end
        32'b???????_?????_?????_110_?????_1100011: begin regs = R12; taken = (a < b); end   // bltu
        32'b???????_?????_?????_111_?????_1100011: begin regs = R12; taken = (a >= b); end  // bgeu
        // ── 取数 ──
        32'b????????????_?????_000_?????_0000011: begin                                     // lb
            regs = W1; mem_rmask = 4'b0001; value = {{24{m[7]}}, m[7:0]};
        end
        32'b????????????_?????_001_?????_0000011: begin                                     // lh
            regs = W1; mem_rmask = 4'b0011; value = {{16{m[15]}}, m[15:0]};
        end
        32'b????????????_?????_010_?????_0000011: begin                                     // lw
            regs = W1; mem_rmask = 4'b1111; value = m;
        end
        32'b????????????_?????_100_?????_0000011: begin                                     // lbu
            regs = W1; mem_rmask = 4'b0001; value = {24'b0, m[7:0]};
        end
        32'b????????????_?????_101_?????_0000011: begin                                     // lhu
            regs = W1; mem_rmask = 4'b0011; value = {16'b0, m[15:0]};
        end
        // ── 存数 ──
        32'b???????_?????_?????_000_?????_0100011: begin                                    // sb
            regs = R12; mem_wmask = 4'b0001;
        end
        32'b???????_?????_?????_001_?????_0100011: begin                                    // sh
            regs = R12; mem_wmask = 4'b0011;
        end
        32'b???????_?????_?????_010_?????_0100011: begin                                    // sw
            regs = R12; mem_wmask = 4'b1111;
        end
        // ── 立即数运算 ──
        32'b????????????_?????_000_?????_0010011: begin regs = W1; value = a + imm_i; end   // addi
        32'b????????????_?????_010_?????_0010011: begin                                     // slti
            regs = W1; value = {31'b0, less(a, imm_i)};
        end
        32'b????????????_?????_011_?????_0010011: begin                                     // sltiu
            regs = W1; value = {31'b0, a < imm_i};
        end
        32'b????????????_?????_100_?????_0010011: begin regs = W1; value = a ^ imm_i; end   // xori
        32'b????????????_?????_110_?????_0010011: begin regs = W1; value = a | imm_i; end   // ori
        32'b????????????_?????_111_?????_0010011: begin regs = W1; value = a & imm_i; end   // andi
        32'b0000000_?????_?????_001_?????_0010011: begin regs = W1; value = a << shamt; end // slli
        32'b0000000_?????_?????_101_?????_0010011: begin regs = W1; value = a >> shamt; end // srli
        32'b0100000_?????_?????_101_?????_0010011: begin                                    // srai
            regs = W1; value = $signed(a) >>> shamt;
        end
        // ── 寄存器运算 ──
        32'b0000000_?????_?????_000_?????_0110011: begin regs = W12; value = a + b; end     // add
        32'b0100000_?????_?????_000_?????_0110011: begin regs = W12; value = a - b; end     // sub
        32'b0000000_?????_?????_001_?????_0110011: begin                                    // sll
            regs = W12; value = a << b[4:0];
        end
        32'b0000000_?????_?????_010_?????_0110011: begin                                    // slt
            regs = W12; value = {31'b0, less(a, b)};
        end
        32'b0000000_?????_?????_011_?????_0110011: begin                                    // sltu
            regs = W12; value = {31'b0, a < b};
        end
        32'b0000000_?????_?????_100_?????_0110011: begin regs = W12; value = a ^ b; end     // xor
        32'b0000000_?????_?????_101_?????_0110011: begin                                    // srl
            regs = W12; value = a >> b[4:0];
        end
        32'b0100000_?????_?????_101_?????_0110011: begin                                    // sra
            regs = W12; value = $signed(a) >>> b[4:0];
        end
        32'b0000000_?????_?????_110_?????_0110011: begin regs = W12; value = a | b; end     // or
        32'b0000000_?????_?????_111_?????_0110011: begin regs = W12; value = a & b; end     // and
        // ── 其他 ──
        32'b????????????_?????_000_?????_0001111: begin end                                 // fence：当作空操作
        32'b000000000001_00000_000_00000_1110011: begin halt = 1'b1; next_pc = pc; end      // ebreak：停机
        default: legal = 1'b0;
        endcase
        if (taken) next_pc = pc + imm_b;
    end

    assign {uses_rs1, uses_rs2} = regs[1:0];
    // 写 x0 等于没写
    assign rd      = regs[2] ? insn[11:7] : 5'd0;
    assign rd_data = (rd != 5'd0) ? value : 32'd0;
    // 访存：取数的地址用 I 型立即数，存数的用 S 型；写出去的是 rs2 的低 1、2 或 4 个字节
    assign mem_addr  = (mem_rmask != 4'b0000) ? a + imm_i :
                       (mem_wmask != 4'b0000) ? a + imm_s : 32'd0;
    assign mem_wdata = b & {{8{mem_wmask[3]}}, {8{mem_wmask[2]}},
                            {8{mem_wmask[1]}}, {8{mem_wmask[0]}}};
endmodule
