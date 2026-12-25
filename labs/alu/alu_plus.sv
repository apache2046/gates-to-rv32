// 在 alu.sv 的基础上多加几种运算，每一组由一个参数打开。用来量一量：多会做一件事，要多花多少
//   ext = 0：和 alu_pkg 的编码一样；空着的三个编码给了 andn、orn、xnor
//   ext = 1：op 选下面 X_ 开头的新运算
module alu_plus #(
    parameter bit INVLOGIC = 1'b1,      // andn、orn、xnor：b 先取反，再做逻辑运算
    parameter bit MINMAX   = 1'b1,      // min、max、minu、maxu
    parameter bit CLZ      = 1'b1,      // 前导零的个数
    parameter bit CPOP     = 1'b1,      // 1 的个数
    parameter bit ROTATE   = 1'b1       // rol、ror：循环移位
) (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [3:0]  op,
    input  logic        ext,
    output logic [31:0] y
);
    localparam logic [3:0] X_MIN = 4'd0, X_MAX = 4'd1, X_MINU = 4'd2, X_MAXU = 4'd3,
                           X_ROL = 4'd4, X_ROR = 4'd5, X_CLZ  = 4'd6, X_CPOP = 4'd7;

    // ── 原来的部分。b 取反现在挪到逻辑运算前面，andn 一族就不用另做电路 ──
    logic        is_cmp, sub, lt, ltu;
    logic [31:0] b_eff, add_y, base;
    logic [32:0] sum;
    logic [4:0]  shamt;

    assign is_cmp = MINMAX && ext && (op[3:2] == 2'b00);
    assign sub    = is_cmp || (!ext && (op == alu_pkg::ALU_SUB || op == alu_pkg::ALU_SLT
                                                               || op == alu_pkg::ALU_SLTU));
    assign b_eff  = (sub || (INVLOGIC && !ext && op[3])) ? ~b : b;
    assign sum    = {1'b0, a} + {1'b0, b_eff} + {32'b0, sub};
    assign add_y  = sum[31:0];
    assign ltu    = ~sum[32];
    assign lt     = (a[31] == b[31]) ? sum[31] : a[31];
    assign shamt  = b[4:0];

    always_comb begin
        case (op)
            alu_pkg::ALU_SLL:            base = a << shamt;
            alu_pkg::ALU_SLT:            base = {31'b0, lt};
            alu_pkg::ALU_SLTU:           base = {31'b0, ltu};
            alu_pkg::ALU_XOR, 4'b1100:   base = a ^ b_eff;      // 1100 = xnor
            alu_pkg::ALU_SRL:            base = a >> shamt;
            alu_pkg::ALU_SRA:            base = $signed(a) >>> shamt;
            alu_pkg::ALU_OR,  4'b1110:   base = a | b_eff;      // 1110 = orn
            alu_pkg::ALU_AND, 4'b1111:   base = a & b_eff;      // 1111 = andn
            default:                     base = add_y;
        endcase
    end

    // ── 真正要添的新电路 ──
    logic [31:0] pick, clz, cpop, rot;
    logic [63:0] turned;
    logic [4:0]  turn;

    // min / max：比较结果是现成的，只多一排二选一。op[1] 选无符号，op[0] 选较大的那个
    assign pick = (op[0] ^ (op[1] ? ltu : lt)) ? a : b;

    // 循环右移：两份 a 接在一起，取 32 位的窗口。左转 n 等于右转 32 - n
    assign turn   = op[0] ? shamt : -shamt;
    assign turned = {a, a} >> turn;
    assign rot    = turned[31:0];

    always_comb begin
        clz  = 32'd32;
        cpop = 32'd0;
        for (int i = 0; i < 32; i++) begin
            if (a[i]) clz = 31 - i;                             // 从低往高看，最后留下的是最高的那个 1
            cpop = cpop + {31'b0, a[i]};
        end
    end

    always_comb begin
        y = base;
        if (ext) begin
            y = 'x;                                             // 没有打开的运算：随综合器怎么省
            if (MINMAX && is_cmp)                         y = pick;
            if (ROTATE && (op == X_ROL || op == X_ROR))   y = rot;
            if (CLZ    && op == X_CLZ)                    y = clz;
            if (CPOP   && op == X_CPOP)                   y = cpop;
        end
    end

    logic unused;
    assign unused = &{1'b0, turned[63:32], X_MIN, X_MAX, X_MINU, X_MAXU};
endmodule
