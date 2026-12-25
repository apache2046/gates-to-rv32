// 处理器各模块共用的常数和类型。用的时候写全名：rv_pkg::OP_LOAD、rv_pkg::ctrl_t
package rv_pkg;
    // ── opcode：指令的最低 7 位，决定指令的大类 ──
    localparam logic [6:0] OP_LUI    = 7'b0110111;
    localparam logic [6:0] OP_AUIPC  = 7'b0010111;
    localparam logic [6:0] OP_JAL    = 7'b1101111;
    localparam logic [6:0] OP_JALR   = 7'b1100111;
    localparam logic [6:0] OP_BRANCH = 7'b1100011;
    localparam logic [6:0] OP_LOAD   = 7'b0000011;
    localparam logic [6:0] OP_STORE  = 7'b0100011;
    localparam logic [6:0] OP_IMM    = 7'b0010011;
    localparam logic [6:0] OP_REG    = 7'b0110011;
    localparam logic [6:0] OP_FENCE  = 7'b0001111;
    localparam logic [6:0] OP_SYSTEM = 7'b1110011;

    // ── 数据通路上三个选择器的选项 ──
    typedef enum logic [1:0] {A_RS1, A_PC, A_ZERO}    a_sel_t;    // ALU 的 a 输入
    typedef enum logic       {B_RS2, B_IMM}           b_sel_t;    // ALU 的 b 输入
    typedef enum logic [1:0] {WB_ALU, WB_MEM, WB_PC4} wb_sel_t;   // 写回寄存器堆的数据

    // ── 译码器的输出：一条指令需要的全部控制信号 ──
    typedef struct packed {
        logic             reg_we;     // 要写寄存器 rd
        logic             uses_rs1;   // 真的要读 rs1（机器码里那 5 位在有些指令里是别的东西）
        logic             uses_rs2;
        a_sel_t           a_sel;
        b_sel_t           b_sel;
        logic [3:0]       alu_op;     // ALU 做什么运算（alu_pkg::alu_op_t 的编码）；【里程碑 2】位数要和 alu_pkg.sv 一致
        wb_sel_t          wb_sel;
        logic             mem_re;     // 取数指令
        logic             mem_we;     // 存数指令
        logic             branch;     // 条件分支
        logic             jump;       // jal 或 jalr
        logic             jalr;       // 是 jalr（目标的最低位要清零）
        logic             halt;       // ebreak：停机
        logic             illegal;    // 不认识的指令。为 1 时，其余各位都不作数
    } ctrl_t;

    // ── 退休记录：一条指令执行完，从外面看它读了什么、写了什么。
    //    每一颗处理器都交出同样格式的记录，测试台只认它（字段取自 RISC-V 的形式化接口 RVFI）──
    typedef struct packed {
        logic        valid;       // 这个周期有一条指令执行完
        logic [31:0] pc;          // 它的地址
        logic [31:0] insn;        // 它的机器码
        logic [31:0] next_pc;     // 它之后该执行的地址
        logic [4:0]  rs1;         // 读的第一个寄存器（没读就是 0）
        logic [31:0] rs1_data;    // 读到的值
        logic [4:0]  rs2;
        logic [31:0] rs2_data;
        logic [4:0]  rd;          // 写的寄存器（没写就是 0）
        logic [31:0] rd_data;     // 写进去的值
        logic [31:0] mem_addr;    // 访存地址
        logic [3:0]  mem_rmask;   // 读了几个字节：0001、0011 或 1111
        logic [3:0]  mem_wmask;   // 写了几个字节
        logic [31:0] mem_rdata;   // 读到的数据（已移到最低位，还没有做符号扩展）
        logic [31:0] mem_wdata;   // 写出的数据（已移到最低位）
        logic        trap;        // 这条指令引发了异常，没有生效（有 trap 机制的核才会是 1）
        logic        intr;        // 这条指令是中断 handler 的第一条
        logic [31:0] cause;       // trap 或 intr 为 1 时，写进 mcause 的值；否则是 0
    } retire_t;
endpackage
