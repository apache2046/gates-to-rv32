// 译码器，利用了没有人在乎的输入和输出。模块名和端口跟 cpu/common/decoder.sv 一样，可以直接顶替。
//   一、illegal 为 1 时，别的控制位是什么都行。所以每个控制位只要在十一种合法的 opcode 上对
//   二、b_sel 没有选立即数时，立即数是什么都行
//   三、移位指令只看立即数的低 5 位
module decoder (
    input  logic [31:0]   insn,
    output rv_pkg::ctrl_t ctrl,
    output logic [31:0]   imm
);
    logic op6, op5, op4, op3, op2, alt;
    logic [2:0] f3;
    assign {op6, op5, op4, op3, op2} = insn[6:2];
    assign f3  = insn[14:12];
    assign alt = insn[30];

    // 十一种合法的 opcode，按 {op6,op5,op4,op3,op2}：
    //   00000 取数   00011 fence  00100 立即数运算  00101 auipc  01000 存数  01100 寄存器运算
    //   01101 lui    11000 分支   11001 jalr        11011 jal    11100 system
    logic system, reg_op, shift, jump, load;
    assign system = op6 & op4;
    assign reg_op = op5 & op4 & ~op2 & ~op6;
    assign shift  = (f3[1:0] == 2'b01);
    assign jump   = op6 & op2;
    assign load   = ~(op5 | op4 | op2);

    // funct7 里除了第 30 位都是 0；第 30 位只有 sub、sra、srai 能是 1
    logic f7_low, f7_ok, known, ebreak;
    assign f7_low = ~|{insn[31], insn[29:25]};
    assign f7_ok  = f7_low & (~alt | (f3 == 3'b101) | (f3 == 3'b000 & op5));
    assign ebreak = ~|{insn[31:21], insn[19:7]} & insn[20];

    always_comb begin
        case ({op6, op5, op4, op3, op2})
            5'b00000: known = ~(f3[1] & f3[0]) & ~(f3[2] & f3[1]);
            5'b00100: known = ~shift | f7_ok;
            5'b01100: known = f7_ok;
            5'b01000: known = ~f3[2] & ~(f3[1] & f3[0]);
            5'b11000: known = f3[2] | ~f3[1];
            5'b11001, 5'b00011: known = ~|f3;
            5'b00101, 5'b01101, 5'b11011: known = 1'b1;
            5'b11100: known = ebreak;
            default:  known = 1'b0;
        endcase
        ctrl.illegal  = ~(known & insn[1] & insn[0]);
        ctrl.reg_we   = ~(system | (op3 & ~op6) | (op5 & ~op4 & ~op2));
        ctrl.uses_rs1 = ~(system | op3 | (op2 & ~op6));
        ctrl.uses_rs2 = op5 & ~op2 & ~system;
        ctrl.a_sel    = rv_pkg::a_sel_t'({op4 & op2 & op5, (op4 & op2 & ~op5) | (op6 & ~op4 & (op3 | ~op2))});
        ctrl.b_sel    = rv_pkg::b_sel_t'(~reg_op);
        ctrl.alu_op   = {alt & (reg_op | shift), f3} & {4{op4 & ~op2 & ~op6}};
        ctrl.wb_sel   = rv_pkg::wb_sel_t'({jump, load});
        ctrl.mem_re   = load;
        ctrl.mem_we   = op5 & ~op4 & ~op6;
        ctrl.branch   = op6 & ~op4 & ~op2;
        ctrl.jump     = jump;
        ctrl.jalr     = jump & ~op3;
        ctrl.halt     = system;
    end

    // 立即数：每一位最多三种来源
    logic is_u, is_j, sb, s;
    assign is_u = op4 & op2;                                    // lui、auipc
    assign is_j = op6 & op3;                                    // jal
    assign sb   = op5 & ~op4 & ~op2;                            // 存数、分支：低 5 位在 rd 的位置上
    assign s    = insn[31];
    always_comb begin
        imm[31]    = s;
        imm[30:20] = is_u ? insn[30:20] : {11{s}};
        imm[19:12] = (is_u | is_j) ? insn[19:12] : {8{s}};
        imm[11]    = is_u ? 1'b0 : is_j ? insn[20] : (sb & op6) ? insn[7] : s;
        imm[10:5]  = insn[30:25] & {6{~is_u}};
        imm[4:1]   = (sb ? insn[11:8] : insn[24:21]) & {4{~is_u}};
        imm[0]     = (sb ? insn[7] & ~op6 : insn[20] & ~is_j) & ~is_u;
    end
endmodule
