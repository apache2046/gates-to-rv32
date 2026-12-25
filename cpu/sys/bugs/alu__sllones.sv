// 算术逻辑单元。加、减、比较共用一个加法器；分支要的三个比较结果也从这里出。纯组合逻辑。
module alu (
    input  logic [31:0] a,
    input  logic [31:0] b,
    input  logic [3:0]  op,             // sys_pkg::ALU_*
    output logic [31:0] y,
    output logic        eq,             // a == b
    output logic        lt,             // 有符号 a < b（op 是减法或比较时才有意义）
    output logic        ltu             // 无符号 a < b
);
    logic        sub;
    logic [32:0] sum;                   // 最高位是进位：做减法时，没有进位表示不够减
    assign sub = op[3] || (op[2:1] == 2'b01);                       // sub，以及 slt、sltu
    assign sum = {1'b0, a} + {1'b0, sub ? ~b : b} + {32'b0, sub};
    assign ltu = !sum[32];
    assign lt  = (a[31] == b[31]) ? sum[31] : a[31];                // 同号看差，异号时负的那个小
    assign eq  = (a == b);

    always_comb begin
        case (op)
            sys_pkg::ALU_SLL:  y = ~(~a << b[4:0]);
            sys_pkg::ALU_SLT:  y = {31'b0, lt};
            sys_pkg::ALU_SLTU: y = {31'b0, ltu};
            sys_pkg::ALU_XOR:  y = a ^ b;
            sys_pkg::ALU_SRL:  y = a >> b[4:0];
            sys_pkg::ALU_SRA:  y = $signed(a) >>> b[4:0];
            sys_pkg::ALU_OR:   y = a | b;
            sys_pkg::ALU_AND:  y = a & b;
            sys_pkg::ALU_B:    y = b;
            default:           y = sum[31:0];                       // 加、减
        endcase
    end
endmodule
