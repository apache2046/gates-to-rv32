// csr.sv 的一份拷贝，改坏了一处。先让测试去找，再来和原文件比较
// 控制与状态寄存器（CSR），只有机器模式（M）的那一份。名字和编号都照《RISC-V 指令集手册》第二卷（特权级）。
//
//   编号             名字                  这里实现了什么
//   0x300            mstatus               MIE（第 3 位）是中断总开关；
//                                          MPIE（第 7 位）是进 trap 之前的 MIE；MPP 恒为 11
//   0x301            misa                  只读常数，说明实现了哪些扩展
//   0x304 / 0x344    mie / mip             每种中断一位：3 软件、7 定时器、11 外部。mip 就是那三根线，只读
//   0x305            mtvec                 trap 的入口。最低位是 1：向量模式，每种中断有自己的入口
//   0x340            mscratch              留给 handler 随便用
//   0x341 0x342 0x343  mepc mcause mtval   从哪里来、为什么来、附带的信息
//   0xB00 / 0xB02    mcycle / minstret     过了几个周期、执行完几条指令，64 位；高半在 0xB80 / 0xB82
//   0xC00 – 0xC02    cycle time instret    同样的数（和定时器的时间），只读；高半在 0xC80 – 0xC82
//   0x310、0xF11 – 0xF15、3 – 31 号性能计数器      规范要求它们存在，允许恒为 0
module csr #(
    parameter logic [31:0] MISA = 32'h4000_0100                    // 第 8 位是 I：RV32I
) (
    input  logic        clk,
    input  logic        rst,
    // ── CSR 指令：csrrw / csrrs / csrrc 以及它们带 i 的版本 ──
    input  logic [11:0] addr,
    input  logic [1:0]  op,            // 01 写入，10 置位，11 清零（就是 funct3 的低两位）
    input  logic        wen,           // 这条指令要写（csrrs / csrrc 的源是 x0 时只读不写）
    input  logic [31:0] src,
    input  logic        commit,        // 这个周期真的执行这条 CSR 指令
    output logic [31:0] rdata,         // 写之前的旧值
    output logic        bad,           // 没有这个 CSR，或者想写只读的
    // ── 进 trap 与返回 ──
    input  logic        trap,          // 这个周期进 trap
    input  logic [31:0] trap_pc,
    input  logic [31:0] trap_cause,
    input  logic [31:0] trap_tval,
    input  logic        mret,          // 这个周期执行 mret
    output logic [31:0] trap_target,   // 进 trap 之后从哪里取指
    output logic [31:0] mepc,
    // ── 中断 ──
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    output logic        irq_pending,   // 有中断在请求，而且两道开关都开着
    output logic [31:0] irq_cause,
    // ── 计数器 ──
    input  logic        retired,       // 这个周期执行完一条指令（引发异常的不算）
    input  logic [63:0] mtime
);
    logic        st_mie, st_mpie;      // mstatus 里的两位
    logic        msie, mtie, meie;     // mie 里的三位
    logic [31:0] mtvec, mscratch, mcause, mtval;
    logic [63:0] mcycle, minstret;

    logic [31:0] mstatus, mie, mip;
    assign mstatus = {19'b0, 2'b11, 3'b0, st_mpie, 3'b0, st_mie, 3'b0};
    assign mie     = {20'b0, meie, 3'b0, mtie, 3'b0, msie, 3'b0};
    assign mip     = {20'b0, irq_external, 3'b0, irq_timer, 3'b0, irq_software, 3'b0};

    // ───────────────────────── 读 ─────────────────────────
    logic perf, exists;
    // 性能计数器那两组：mhpmcounter3 – 31 和它们的高半，mhpmevent3 – 31
    assign perf = (addr[11:5] == 7'b1011_000 || addr[11:5] == 7'b1011_100
                   || addr[11:5] == 7'b0011_001) && addr[4:0] >= 5'd3;

    always_comb begin
        exists = 1'b1;
        rdata  = 32'd0;                          // 存在但恒为 0 的 CSR 很多，默认值就取 0
        case (addr)
            12'h300:          rdata = mstatus;
            12'h301:          rdata = MISA;
            12'h304:          rdata = mie;
            12'h305:          rdata = mtvec;
            12'h340:          rdata = mscratch;
            12'h341:          rdata = mepc;
            12'h342:          rdata = mcause;
            12'h343:          rdata = mtval;
            12'h344:          rdata = mip;
            12'hB00, 12'hC00: rdata = mcycle[31:0];
            12'hB80, 12'hC80: rdata = mcycle[63:32];
            12'hB02, 12'hC02: rdata = minstret[31:0];
            12'hB82, 12'hC82: rdata = minstret[63:32];
            12'hC01:          rdata = mtime[31:0];
            12'hC81:          rdata = mtime[63:32];
            12'h310, 12'hF11, 12'hF12, 12'hF13, 12'hF14, 12'hF15: ;
            default:          exists = perf;
        endcase
    end
    assign bad = !exists || (wen && addr[11:10] == 2'b11);        // 编号以 11 开头的 CSR 只读

    // ───────────────────────── 中断 ─────────────────────────
    // 两道开关：mie 里各管一种，mstatus.MIE 管全部。几种一起来时，外部的先，软件的其次，定时器最后
    assign irq_pending = st_mie && ((mip & mie) != 32'd0);
    assign irq_cause   = (irq_external && meie) ? 32'h8000_000B :
                         (irq_software && msie) ? 32'h8000_0003 : 32'h8000_0007;

    // 入口：向量模式只对中断有效，第 n 号中断从 基址 + 4n 进去；异常总是走基址
    logic by_number;
    assign by_number   = mtvec[0] && trap_cause[31];
    assign trap_target = {mtvec[31:2], 2'b00}
                         + (by_number ? {25'b0, trap_cause[4:0], 2'b00} : 32'd0);

    // ───────────────────────── 写 ─────────────────────────
    logic [31:0] wdata;
    always_comb begin
        case (op)
            2'b10:   wdata = rdata | src;
            2'b11:   wdata = rdata & ~src;
            default: wdata = src;
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            st_mie   <= 1'b0;                                      // 复位之后中断是关着的
            st_mpie  <= 1'b0;
            {meie, mtie, msie} <= 3'b000;
            mtvec    <= 32'd0;
            mscratch <= 32'd0;
            mepc     <= 32'd0;
            mcause   <= 32'd0;
            mtval    <= 32'd0;
            mcycle   <= 64'd0;
            minstret <= 64'd0;
        end else begin
            mcycle <= mcycle + 64'd1;
            if (retired) minstret <= minstret + 64'd1;

            if (trap) begin
                // 进 trap：记下从哪里来、为什么来；把中断关掉，原来的开关存进 MPIE
                st_mpie <= st_mie;
                st_mie  <= 1'b0;
                mepc    <= trap_pc;
                mcause  <= trap_cause;
                mtval   <= trap_tval;
            end else if (mret) begin
                // 返回：中断开关恢复成进来之前的样子
                st_mie  <= st_mie;
                st_mpie <= 1'b1;
            end else if (commit && wen) begin
                case (addr)
                    12'h300: {st_mpie, st_mie}  <= {wdata[7], wdata[3]};
                    12'h304: {meie, mtie, msie} <= {wdata[11], wdata[7], wdata[3]};
                    12'h305: mtvec    <= {wdata[31:2], 1'b0, wdata[0]};
                    12'h340: mscratch <= wdata;
                    12'h341: mepc     <= {wdata[31:2], 2'b00};     // 指令的地址总是 4 的倍数
                    12'h342: mcause   <= wdata;
                    12'h343: mtval    <= wdata;
                    // 写计数器：写进去的数代替这个周期的加 1，所以整个 64 位一起赋值
                    12'hB00: mcycle   <= {mcycle[63:32], wdata};
                    12'hB80: mcycle   <= {wdata, mcycle[31:0]};
                    12'hB02: minstret <= {minstret[63:32], wdata};
                    12'hB82: minstret <= {wdata, minstret[31:0]};
                    default: ;                                     // 其余的写不进去
                endcase
            end
        end
    end
endmodule
