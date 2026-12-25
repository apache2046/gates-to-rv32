// 双发射处理器各段之间传的东西。名字和五级流水的处理器一样，只是每一段有两个槽：0 号装老的一条，1 号装新的一条。
// 这些类型写在 package 外面：里面用到了 rv_pkg 的类型，而 Yosys 自带的前端还不认得“一个包里用另一个包的类型”

// ── 取指队列里的一格 ──
typedef struct packed {
    logic [31:0] pc;
    logic [31:0] insn;
    logic [31:0] pred_next;       // 取指时猜的下一条指令的地址，到 EX 段再核对
    logic        fault;           // 这个地址上没有内存，insn 不作数
} fetch_t;

// ── 一个槽空着的原因。每个周期有两个槽，每个空槽恰好记一个原因 ──
typedef enum logic [3:0] {
    W_OK     = 4'd0,              // 没有空
    W_REFILL = 4'd1,              // 刚改过方向，新的指令还在路上
    W_FETCH  = 4'd2,              // 队列里的指令不够
    W_LATE   = 4'd3,              // 操作数要等 EX 段那条取数（乘除、CSR 也一样）的结果
    W_HOLD   = 4'd4,              // 后面的段堵着：除法没算完，或者存储器没有应答
    W_ALONE  = 4'd5,              // CSR 一类的指令必须单独走
    W_RAW    = 4'd6,              // 第二条要用第一条的结果
    W_MEM    = 4'd7,              // 两条都要访存，口只有一个
    W_CTRL   = 4'd8,              // 两条都可能改方向
    W_MULDIV = 4'd9,              // 两条都要乘除，部件只有一个
    W_SINGLE = 4'd10              // 关掉了双发射（DUAL = 0）
} why_t;

// ── 配对时要看的几样，从译码结果里挑出来 ──
typedef struct packed {
    logic        valid;
    logic        alone;           // 必须单独走
    logic        mem;             // 要用访存口
    logic        muldiv;          // 要用乘除部件
    logic        cf;              // 分支或跳转
    logic        we;              // 要写寄存器（已经排除 x0）
    logic [4:0]  rd;
    logic        uses_rs1;
    logic        uses_rs2;
    logic [4:0]  rs1;
    logic [4:0]  rs2;
} pick_t;

// ── SYSTEM 指令和异常的信息，和控制信号一样跟着指令往后走 ──
typedef struct packed {
    logic        csr;             // 是一条 CSR 指令
    logic [1:0]  csr_op;          // 01 写入，10 置位，11 清零
    logic        csr_wen;         // 确实要写
    logic        csr_imm;         // 源操作数是 5 位立即数，不是 rs1
    logic        mret;
    logic        exc;             // 这条指令引发了异常
    logic [3:0]  cause;           // 异常的编号（mcause 的值）
    logic [31:0] tval;            // 附带的信息（mtval 的值）
} sys_t;

// ── 级间寄存器。每一种都有两份：id_ex0 和 id_ex1，ex_mem0 和 ex_mem1，mem_wb0 和 mem_wb1 ──
typedef struct packed {
    logic            valid;
    logic [31:0]     pc;
    logic [31:0]     insn;
    logic [31:0]     pred_next;
    rv_pkg::ctrl_t   ctrl;
    logic            muldiv;
    sys_t            sys;
    logic [31:0]     imm;
    logic [31:0]     rs1_data;    // 在 ID 段从寄存器堆读到的值，可能已经过时
    logic [31:0]     rs2_data;
} id_ex_t;

typedef struct packed {
    logic            valid;
    logic [31:0]     pc;
    rv_pkg::ctrl_t   ctrl;
    logic            muldiv;
    sys_t            sys;
    logic [11:0]     csr_addr;
    logic [4:0]      rd;
    logic [2:0]      funct3;
    logic [31:0]     result;      // ALU 的结果；对 jal / jalr 是 pc + 4；对 CSR 指令是源操作数
    logic [31:0]     store_data;
    rv_pkg::retire_t ret;         // 退休记录，边走边填（只为验证）
} ex_mem_t;

typedef struct packed {
    logic            valid;
    logic            we;          // 要写寄存器（已经排除 x0 和引发异常的指令）
    logic            halt;
    logic [4:0]      rd;
    logic [31:0]     wb_data;
    rv_pkg::retire_t ret;
} mem_wb_t;

// ── 性能计数用的脉冲，每个周期一份（只给测试台看）──
typedef struct packed {
    logic            count;       // 这个周期算数：复位之后，停机之前
    why_t            why0;        // 两个槽各自空着的原因
    why_t            why1;
    logic [2:0]      squashed;    // 已经离开 ID 段、后来又作废的有几条
    logic            cf;          // EX 段有一条分支或跳转
    logic            wrong;       // 它猜错了
} perf_t;
