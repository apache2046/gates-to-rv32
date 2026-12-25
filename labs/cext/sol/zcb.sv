// 练习 zcb 的参考答案
// 压缩指令展开器：每条 16 位指令都有一条等价的 32 位指令，这里把它拼出来。纯组合逻辑。
// 后面的译码、执行因此完全不知道压缩指令的存在，只需要知道这条指令占 2 个字节。
//
// 先按最低两位（op）和最高三位（funct3）分派。rs1s、rs2s 是只有 3 位的寄存器号，表示 x8 – x15。
// 保留的、留给自定义扩展的、只属于 RV64 或浮点的编码，一律报 bad。
module rvc (
    input  logic [15:0] c,
    output logic [31:0] insn,
    output logic        bad
);
    logic [4:0]  rd, rs2, rs1s, rs2s;
    logic [11:0] imm6;                          // 多数算术指令的 6 位立即数，符号扩展到 12 位
    assign rd   = c[11:7];
    assign rs2  = c[6:2];
    assign rs1s = {2'b01, c[9:7]};
    assign rs2s = {2'b01, c[4:2]};
    assign imm6 = {{7{c[12]}}, c[6:2]};

    // 被打散的立即数：每一位在哪里，抄自手册的表。这样排是为了让展开器的选择器最小
    logic [11:0] imm_4spn, imm_16sp, imm_lw, imm_lwsp, imm_swsp;
    logic [20:1] imm_j;                         // 跳转的偏移总是偶数，最低位不用存
    logic [12:1] imm_b;
    assign imm_4spn = {2'b0, c[10:7], c[12:11], c[5], c[6], 2'b0};
    assign imm_16sp = {{3{c[12]}}, c[4:3], c[5], c[2], c[6], 4'b0};
    assign imm_lw   = {5'b0, c[5], c[12:10], c[6], 2'b0};
    assign imm_lwsp = {4'b0, c[3:2], c[12], c[6:4], 2'b0};
    assign imm_swsp = {4'b0, c[8:7], c[12:9], 2'b0};
    assign imm_j    = {{10{c[12]}}, c[8], c[10:9], c[6], c[7], c[2], c[11], c[5:3]};
    assign imm_b    = {{5{c[12]}}, c[6:5], c[2], c[11:10], c[4:3]};

    // 拼 32 位指令用的几种格式
    function automatic logic [31:0] i_type(input logic [11:0] imm, input logic [4:0] rs1,
                                           input logic [2:0] f3, input logic [4:0] rdx,
                                           input logic [6:0] op);
        i_type = {imm, rs1, f3, rdx, op};
    endfunction
    function automatic logic [31:0] sw(input logic [11:0] imm, input logic [4:0] rs1,
                                       input logic [4:0] src);
        sw = {imm[11:5], src, rs1, 3'b010, imm[4:0], sys_pkg::OP_STORE};
    endfunction
    // sb、sh
    function automatic logic [31:0] narrow(input logic [2:0] f3, input logic [1:0] imm,
                                           input logic [4:0] rs1, input logic [4:0] src);
        narrow = {7'd0, src, rs1, f3, 3'd0, imm, sys_pkg::OP_STORE};
    endfunction
    function automatic logic [31:0] r_type(input logic [6:0] f7, input logic [4:0] src2,
                                           input logic [4:0] src1, input logic [2:0] f3,
                                           input logic [4:0] rdx);
        r_type = {f7, src2, src1, f3, rdx, sys_pkg::OP_REG};
    endfunction
    function automatic logic [31:0] jal(input logic [20:1] imm, input logic [4:0] rdx);
        jal = {imm[20], imm[10:1], imm[11], imm[19:12], rdx, sys_pkg::OP_JAL};
    endfunction
    function automatic logic [31:0] branch(input logic [12:1] imm, input logic [4:0] rs1,
                                           input logic ne);
        branch = {imm[12], imm[10:5], 5'd0, rs1, 2'b00, ne, imm[4:1], imm[11], sys_pkg::OP_BRANCH};
    endfunction

    always_comb begin
        insn = {16'b0, c};
        bad  = 1'b0;
        case ({c[1:0], c[15:13]})
            // ── op = 00 ──
            5'b00_000: begin                                 // c.addi4spn；全 0 的编码落在这里
                insn = i_type(imm_4spn, 5'd2, 3'b000, rs2s, sys_pkg::OP_IMM);
                bad  = (c[12:5] == 8'd0);
            end
            5'b00_010: insn = i_type(imm_lw, rs1s, 3'b010, rs2s, sys_pkg::OP_LOAD);  // c.lw
            5'b00_100: begin                                 // Zcb：字节和半字的 load、store
                case (c[12:10])
                    3'b000:                                  // c.lbu
                        insn = i_type({10'd0, c[5], c[6]}, rs1s, 3'b100, rs2s, sys_pkg::OP_LOAD);
                    3'b001:                                  // c[6] 是 1：c.lh，否则 c.lhu
                        insn = i_type({10'd0, c[5], 1'b0}, rs1s, c[6] ? 3'b001 : 3'b101, rs2s,
                                      sys_pkg::OP_LOAD);
                    3'b010:                                  // c.sb
                        insn = narrow(3'b000, {c[5], c[6]}, rs1s, rs2s);
                    3'b011: begin                            // c.sh
                        insn = narrow(3'b001, {c[5], 1'b0}, rs1s, rs2s);
                        bad  = c[6];
                    end
                    default: bad = 1'b1;
                endcase
            end
            5'b00_110: insn = sw(imm_lw, rs1s, rs2s);                               // c.sw
            // ── op = 01 ──
            5'b01_000: insn = i_type(imm6, rd, 3'b000, rd, sys_pkg::OP_IMM);        // c.addi、c.nop
            5'b01_001: insn = jal(imm_j, 5'd1);                                     // c.jal
            5'b01_010: insn = i_type(imm6, 5'd0, 3'b000, rd, sys_pkg::OP_IMM);      // c.li
            5'b01_011: begin
                if (rd == 5'd2)                                                     // c.addi16sp
                    insn = i_type(imm_16sp, 5'd2, 3'b000, 5'd2, sys_pkg::OP_IMM);
                else            insn = {{15{c[12]}}, c[6:2], rd, sys_pkg::OP_LUI};  // c.lui
                bad = ({c[12], c[6:2]} == 6'd0);
            end
            5'b01_100: begin
                case (c[11:10])
                    2'b00, 2'b01:                                                  // c.srli、c.srai
                        insn = i_type({1'b0, c[10], 5'b0, c[6:2]}, rs1s, 3'b101, rs1s,
                                      sys_pkg::OP_IMM);
                    2'b10: insn = i_type(imm6, rs1s, 3'b111, rs1s, sys_pkg::OP_IMM);  // c.andi
                    default: begin
                        case (c[6:5])
                            2'b00:   insn = r_type(7'h20, rs2s, rs1s, 3'b000, rs1s);  // c.sub
                            2'b01:   insn = r_type(7'h00, rs2s, rs1s, 3'b100, rs1s);  // c.xor
                            2'b10:   insn = r_type(7'h00, rs2s, rs1s, 3'b110, rs1s);  // c.or
                            default: insn = r_type(7'h00, rs2s, rs1s, 3'b111, rs1s);  // c.and
                        endcase
                    end
                endcase
                // 移位量只有 5 位；c[12] = 1 的减法一组属于 RV64。只有 c.andi 用得到 c[12]
                bad = c[12] && (c[11:10] != 2'b10);
                if (c[12:10] == 3'b111) begin                // Zcb：RV64 的减法那一组里，空着的编码
                    bad = 1'b0;
                    if (c[6:5] == 2'b10)                     // c.mul
                        insn = r_type(7'h01, rs2s, rs1s, 3'b000, rs1s);
                    else if (c[6:2] == 5'b11_000)            // c.zext.b
                        insn = i_type(12'h0ff, rs1s, 3'b111, rs1s, sys_pkg::OP_IMM);
                    else if (c[6:2] == 5'b11_101)            // c.not
                        insn = i_type(12'hfff, rs1s, 3'b100, rs1s, sys_pkg::OP_IMM);
                    else
                        bad = 1'b1;
                end
            end
            5'b01_101: insn = jal(imm_j, 5'd0);                                     // c.j
            5'b01_110: insn = branch(imm_b, rs1s, 1'b0);                            // c.beqz
            5'b01_111: insn = branch(imm_b, rs1s, 1'b1);                            // c.bnez
            // ── op = 10 ──
            5'b10_000: begin                                                        // c.slli
                insn = i_type({7'h00, c[6:2]}, rd, 3'b001, rd, sys_pkg::OP_IMM);
                bad  = c[12];
            end
            5'b10_010: begin                                                        // c.lwsp
                insn = i_type(imm_lwsp, 5'd2, 3'b010, rd, sys_pkg::OP_LOAD);
                bad  = (rd == 5'd0);
            end
            5'b10_100: begin
                if (rs2 != 5'd0)                                                    // c.mv、c.add
                    insn = r_type(7'h00, rs2, c[12] ? rd : 5'd0, 3'b000, rd);
                else if (rd != 5'd0)                                                // c.jr、c.jalr
                    insn = i_type(12'd0, rd, 3'b000, {4'b0, c[12]}, sys_pkg::OP_JALR);
                else begin                                                          // c.ebreak
                    insn = 32'h0010_0073;
                    bad  = !c[12];
                end
            end
            5'b10_110: insn = sw(imm_swsp, 5'd2, rs2);                              // c.swsp
            default:   bad = 1'b1;                                                  // 浮点、保留
        endcase
    end
endmodule
