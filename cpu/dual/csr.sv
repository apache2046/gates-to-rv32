// 控制与状态寄存器，只有 M 模式。和单发射的那一份相比只有一处不同：一个周期可能退休两条指令，minstret 一次能加 2
module csr #(
    parameter bit M_EXT = 1'b1                 // 只影响 misa 读出来的值
) (
    input  logic        clk,
    input  logic        rst,
    // ── CSR 指令：csrrw / csrrs / csrrc 以及它们带 i 的版本 ──
    input  logic [11:0] addr,
    input  logic [1:0]  op,                    // 01 写入，10 置位，11 清零
    input  logic        wen,                   // 这条指令确实要写（csrrs / csrrc 的源是 x0 时不写）
    input  logic [31:0] src,
    input  logic        commit,                // 这个周期真的执行它
    output logic [31:0] rdata,                 // 写之前的旧值
    output logic        bad,                   // 没有这个 CSR，或者想写只读的 CSR
    // ── 进 trap、出 trap ──
    input  logic        trap,
    input  logic [31:0] trap_pc,
    input  logic [31:0] trap_cause,
    input  logic [31:0] trap_tval,
    input  logic        mret,
    output logic [31:0] trap_target,           // handler 的入口
    output logic [31:0] mepc,
    // ── 中断 ──
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    output logic        irq_pending,           // 有中断在请求，而且允许响应
    output logic [31:0] irq_cause,
    // ── 计数器 ──
    input  logic [63:0] mtime,
    input  logic [1:0]  retired                // 这个周期执行完几条
);
    logic        mie, mpie;                    // mstatus 里的两位；MPP 恒为 11，因为只有 M 模式
    logic        meie, mtie, msie;             // mie 里的三位
    logic [31:0] mtvec, mscratch, mcause, mtval;
    logic [63:0] mcycle, minstret;

    // ── 中断：外部 > 软件 > 定时器 ──
    assign irq_pending = mie && ((meie && irq_external) || (msie && irq_software) || (mtie && irq_timer));
    assign irq_cause   = (meie && irq_external) ? 32'h8000_000B : (msie && irq_software) ? 32'h8000_0003 : 32'h8000_0007;

    // mtvec 的最低位是 1 时，第 n 号中断的入口在 base + 4 * n；异常总是去 base
    assign trap_target = {mtvec[31:2], 2'b00} + ((mtvec[0] && trap_cause[31]) ? {26'b0, trap_cause[3:0], 2'b00} : 32'd0);

    // ── 读 ──
    logic known;
    always_comb begin
        known = 1'b1;
        case (addr)
            12'h300: rdata = {19'b0, 2'b11, 3'b0, mpie, 3'b0, mie, 3'b0};             // mstatus
            12'h301: rdata = {19'h20000, M_EXT, 12'h100};                             // misa：RV32I 加上 M
            12'h304: rdata = {20'b0, meie, 3'b0, mtie, 3'b0, msie, 3'b0};             // mie
            12'h305: rdata = mtvec;
            12'h340: rdata = mscratch;
            12'h341: rdata = mepc;
            12'h342: rdata = mcause;
            12'h343: rdata = mtval;
            12'h344: rdata = {20'b0, irq_external, 3'b0, irq_timer, 3'b0, irq_software, 3'b0};      // mip
            12'hB00, 12'hC00: rdata = mcycle[31:0];
            12'hB80, 12'hC80: rdata = mcycle[63:32];
            12'hC01:          rdata = mtime[31:0];
            12'hC81:          rdata = mtime[63:32];
            12'hB02, 12'hC02: rdata = minstret[31:0];
            12'hB82, 12'hC82: rdata = minstret[63:32];
            12'h310, 12'hF11, 12'hF12, 12'hF13, 12'hF14, 12'hF15: rdata = 32'd0;      // 必须存在，读出 0
            default: begin                                                            // 29 个性能计数器也必须存在
                rdata = 32'd0;
                known = (addr[4:0] >= 5'd3) && (addr[11:5] == 7'h58 || addr[11:5] == 7'h5C || addr[11:5] == 7'h19);
            end
        endcase
    end
    assign bad = !known || (wen && addr[11:10] == 2'b11);                             // 编号最高两位是 11 的只读

    // ── 写 ──
    logic [31:0] wdata;
    logic        write;
    assign write = commit && wen && !bad;
    always_comb begin
        case (op)
            2'b10:   wdata = rdata | src;
            2'b11:   wdata = rdata & ~src;
            default: wdata = src;
        endcase
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            {mie, mpie, meie, mtie, msie} <= '0;
            {mtvec, mscratch, mepc, mcause, mtval} <= '0;
        end else if (trap) begin                                 // 记下从哪里来、为什么来，同时关掉中断
            mpie   <= mie;
            mie    <= 1'b0;
            mepc   <= trap_pc;
            mcause <= trap_cause;
            mtval  <= trap_tval;
        end else if (mret) begin                                 // 中断开关恢复成进来之前的样子
            mie    <= mpie;
            mpie   <= 1'b1;
        end else if (write) begin
            case (addr)
                12'h300: begin mie <= wdata[3]; mpie <= wdata[7]; end
                12'h304: {meie, mtie, msie} <= {wdata[11], wdata[7], wdata[3]};
                12'h305: mtvec    <= {wdata[31:2], 1'b0, wdata[0]};
                12'h340: mscratch <= wdata;
                12'h341: mepc     <= {wdata[31:2], 2'b00};
                12'h342: mcause   <= wdata;
                12'h343: mtval    <= wdata;
                default: ;                                       // misa、mip……：可以写，写了也不变
            endcase
        end
    end

    // 写计数器的那条指令，自己不再让它加一
    always_ff @(posedge clk) begin
        if (rst)                             mcycle <= 64'd0;
        else if (write && addr == 12'hB00)   mcycle[31:0]  <= wdata;
        else if (write && addr == 12'hB80)   mcycle[63:32] <= wdata;
        else                                 mcycle <= mcycle + 64'd1;
    end
    always_ff @(posedge clk) begin
        if (rst)                             minstret <= 64'd0;
        else if (write && addr == 12'hB02)   minstret[31:0]  <= wdata;
        else if (write && addr == 12'hB82)   minstret[63:32] <= wdata;
        else                                 minstret <= minstret + {62'b0, retired};
    end
endmodule
