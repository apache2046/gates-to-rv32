// core_sys 各模块共用的常数和类型。用的时候写全名：sys_pkg::OP_LOAD、sys_pkg::ctrl_t。
package sys_pkg;
    // ── opcode：指令的最低 7 位 ──
    localparam logic [6:0] OP_LOAD   = 7'b0000011;
    localparam logic [6:0] OP_CUSTOM = 7'b0001011;      // custom-0：规范留给自定义指令的
    localparam logic [6:0] OP_FENCE  = 7'b0001111;      // fence、fence.i
    localparam logic [6:0] OP_IMM    = 7'b0010011;
    localparam logic [6:0] OP_AUIPC  = 7'b0010111;
    localparam logic [6:0] OP_STORE  = 7'b0100011;
    localparam logic [6:0] OP_AMO    = 7'b0101111;      // lr、sc、amo*
    localparam logic [6:0] OP_REG    = 7'b0110011;      // 寄存器运算，也包括乘除
    localparam logic [6:0] OP_LUI    = 7'b0110111;
    localparam logic [6:0] OP_BRANCH = 7'b1100011;
    localparam logic [6:0] OP_JALR   = 7'b1100111;
    localparam logic [6:0] OP_JAL    = 7'b1101111;
    localparam logic [6:0] OP_SYSTEM = 7'b1110011;

    // ── ALU 的运算：{funct7[5], funct3}，和机器码里的写法相同；ALU_B 是把 b 原样送出去 ──
    localparam logic [3:0] ALU_ADD  = 4'b0000;
    localparam logic [3:0] ALU_SUB  = 4'b1000;
    localparam logic [3:0] ALU_SLL  = 4'b0001;
    localparam logic [3:0] ALU_SLT  = 4'b0010;
    localparam logic [3:0] ALU_SLTU = 4'b0011;
    localparam logic [3:0] ALU_XOR  = 4'b0100;
    localparam logic [3:0] ALU_SRL  = 4'b0101;
    localparam logic [3:0] ALU_SRA  = 4'b1101;
    localparam logic [3:0] ALU_OR   = 4'b0110;
    localparam logic [3:0] ALU_AND  = 4'b0111;
    localparam logic [3:0] ALU_B    = 4'b1111;

    // ── 特权级、异常和中断的编号（mcause 的值）──
    localparam logic [1:0] PRIV_U = 2'b00;
    localparam logic [1:0] PRIV_M = 2'b11;
    localparam logic [3:0] EXC_TARGET       = 4'd0;     // 跳转目标没有对齐（只在没有 C 扩展时）
    localparam logic [3:0] EXC_FETCH        = 4'd1;
    localparam logic [3:0] EXC_ILLEGAL      = 4'd2;
    localparam logic [3:0] EXC_BREAKPOINT   = 4'd3;
    localparam logic [3:0] EXC_LOAD_ALIGN   = 4'd4;
    localparam logic [3:0] EXC_LOAD_FAULT   = 4'd5;
    localparam logic [3:0] EXC_STORE_ALIGN  = 4'd6;     // store 和原子操作都算“写”
    localparam logic [3:0] EXC_STORE_FAULT  = 4'd7;
    localparam logic [3:0] EXC_ECALL_U      = 4'd8;
    localparam logic [3:0] EXC_ECALL_M      = 4'd11;
    localparam logic [3:0] IRQ_SOFTWARE     = 4'd3;
    localparam logic [3:0] IRQ_TIMER        = 4'd7;
    localparam logic [3:0] IRQ_EXTERNAL     = 4'd11;

    // ── 译码器的输出：一条指令需要的全部控制信号，跟着指令一直走到 M 段 ──
    typedef enum logic [2:0] {
        SYS_NONE, SYS_ECALL, SYS_EBREAK, SYS_MRET, SYS_WFI, SYS_FENCE_I
    } sys_op_t;

    typedef struct packed {
        logic       uses_rs1;       // 真的读 rs1、rs2：决定要不要等前面的结果
        logic       uses_rs2;
        logic       reg_we;         // 写 rd（rd 是 x0 时为 0，后面就不用再管 x0）
        logic [3:0] alu_op;
        logic       b_imm;          // ALU 的 b 输入：1 = 立即数，0 = rs2
        logic       branch;
        logic       jal;
        logic       jalr;
        logic       auipc;
        logic       muldiv;         // 哪一种乘除看 funct3
        logic       load;
        logic       store;
        logic       atomic;         // lr、sc、amo*：哪一种看机器码的 [31:27]
        logic       csr;
        logic       custom;         // 自定义指令：做什么由 custom_unit.sv 决定
        sys_op_t    sys;
        logic [2:0] funct3;
    } ctrl_t;

    // ── 分支预测 ──
    localparam int HIST_W = 8;          // 全局历史记住最近几次分支
    localparam int RAS_W  = 3;          // 返回地址栈有 2 的几次方项

    // 改变 pc 的四类指令
    typedef enum logic [1:0] {CF_BRANCH, CF_JUMP, CF_CALL, CF_RETURN} cf_kind_t;

    // 预测那一刻的现场。跟着指令走到 M 段：更新表格要用，猜错了还要靠它恢复
    typedef struct packed {
        logic [HIST_W-1:0] hist;        // 当时的全局历史
        logic [RAS_W-1:0]  ras_ptr;     // 当时返回地址栈的栈顶
        logic [1:0]        cnt;         // 当时读到的两位计数器
    } bp_meta_t;

    // M 段告诉预测器：这条指令实际上怎么走的
    typedef struct packed {
        logic        valid;             // M 段有一条不会被取消的指令，这是它在 M 的第一个周期
        logic        is_cf;             // 它是改变 pc 的指令；类别看 kind
        cf_kind_t    kind;
        logic        taken;
        logic        wrong;             // 猜错了
        logic [31:0] last_half;         // 指令最后一个半字的地址：BTB 按它存放
        logic [31:0] target;            // 实际去的地方
        logic [31:0] link;              // 顺序的下一条：call 的返回地址
        bp_meta_t    meta;
    } bp_update_t;

    // ── 取指单元交给 D 段的一条指令 ──
    typedef struct packed {
        logic [31:0] pc;
        logic [31:0] raw;               // 取到的机器码；压缩指令在低 16 位，高位是 0
        logic [31:0] insn;              // 展开成 32 位之后的指令
        logic        is32;              // 占 4 个字节（否则 2 个）
        logic        bad_c;             // 16 位编码不合法
        logic        fault;             // 取指出错
        logic        fault_hi;          // 出错的是第二个半字
        logic        replay;            // 预测器把跳转点放在了指令中间：拼不出这条指令，要重取
        logic [31:0] pred_next;         // 前端接着去了哪里
        bp_meta_t    meta;
    } fetched_t;

    // ── 气泡的来历：M 段每个周期要么提交一条指令，要么恰好有一个原因 ──
    typedef enum logic [2:0] {
        WHY_FRONT,                      // 前端供不上：队列空、改向之后的空当
        WHY_FETCH,                      // 等指令从存储器来（I-cache miss）
        WHY_BRANCH,                     // 猜错了，正在重新取指
        WHY_SERIAL,                     // trap、mret、fence.i、wfi、调试
        WHY_USE,                        // 等前一条 load / CSR / 乘法 / 自定义指令的结果
        WHY_MULDIV,                     // 等除法器、逐位的乘法、自定义单元
        WHY_DATA,                       // 等 D-cache：miss、写缓冲满
        WHY_BUS                         // 等不经过 cache 的读写
    } why_t;

    // ── 性能事件：每一位都是持续一个周期的脉冲 ──
    typedef struct packed {
        logic       retire;             // 提交了一条指令（引发异常的不算）
        logic       stall;              // 没有提交；原因看 why。每个周期 retire + stall = 1
        why_t       why;
        logic       branch;             // 条件分支
        logic       branch_wrong;       //   猜错
        logic       jump;               // jal、jalr，不含函数返回
        logic       jump_wrong;
        logic       ret;                // 函数返回
        logic       ret_wrong;
        logic       ic_access;          // 向 I-cache 要了一个字（可能属于猜错的路径）
        logic       ic_miss;
        logic       dc_access;
        logic       dc_miss;
        logic       dc_writeback;       // 写回了一条脏行
    } perf_t;

    // ── 退休记录：一条指令执行完，从外面看它读了什么、写了什么（和 rv_pkg::retire_t 逐位相同）──
    typedef struct packed {
        logic        valid;
        logic [31:0] pc;
        logic [31:0] insn;
        logic [31:0] next_pc;
        logic [4:0]  rs1;               // 没用到就是 0
        logic [31:0] rs1_data;
        logic [4:0]  rs2;
        logic [31:0] rs2_data;
        logic [4:0]  rd;                // 没写就是 0
        logic [31:0] rd_data;
        logic [31:0] mem_addr;
        logic [3:0]  mem_rmask;         // 读、写了几个字节：0001、0011 或 1111
        logic [3:0]  mem_wmask;
        logic [31:0] mem_rdata;         // 已移到最低位，符号扩展之前
        logic [31:0] mem_wdata;
        logic        trap;              // 引发了异常，没有生效
        logic        intr;              // 中断 handler 的第一条指令
        logic [31:0] cause;             // 上面两位有一位是 1 时：写进 mcause 的值
    } retire_t;

    // ── 调试命令（处理器停住时才接受）──
    typedef enum logic [1:0] {DBG_GPR, DBG_CSR, DBG_MEM} dbg_kind_t;
    typedef struct packed {
        logic        write;
        dbg_kind_t   kind;
        logic [1:0]  size;              // 存储器：0 = 字节，1 = 半字，2 = 字
        logic [31:0] addr;              // 寄存器号、CSR 号，或者存储器地址
        logic [31:0] wdata;
    } dbg_cmd_t;
endpackage
