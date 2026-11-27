// 错误 T4：mret 没有把中断开关恢复回去
// （由 csr.sv 改一处得到：mie <= mpie;  →  mie <= mie;）
// 控制与状态寄存器（CSR）：机器模式里和“陷入”有关的那几个。
//
//   0x300 mstatus   只有两位有用：MIE（第 3 位，总的中断开关）、MPIE（第 7 位，陷入前 MIE 的值）
//   0x304 mie       第 7 位 MTIE：允许定时器中断
//   0x305 mtvec     陷入时跳到哪里
//   0x340 mscratch  留给处理程序随便用的一个寄存器
//   0x341 mepc      陷入时被打断的指令的地址
//   0x342 mcause    陷入的原因：最高位是 1 表示中断
//   0x343 mtval     附带的信息：出错的地址，或者那条非法指令本身
//   0x344 mip       第 7 位 MTIP：定时器中断正在请求（只读）
//   0x301 misa、0xF11–0xF14：只读的常数
module csr (
    input  logic        clk,
    input  logic        rst,
    // ── 指令读写：csrrw / csrrs / csrrc 以及它们带 i 的版本 ──
    input  logic [11:0] addr,
    input  logic [1:0]  op,            // 01 = 写入，10 = 置位，11 = 清零
    input  logic        wen,           // 这条指令确实要写（csrrs / csrrc 的源是 x0 时不写）
    input  logic [31:0] src,
    input  logic        commit,        // 本拍真的执行这条 CSR 指令
    output logic [31:0] rdata,         // 写之前的旧值
    output logic        bad,           // 没有这个 CSR，或者想写只读的 CSR
    // ── 陷入与返回 ──
    input  logic        trap,          // 本拍进入陷入
    input  logic [31:0] trap_pc,
    input  logic [31:0] trap_cause,
    input  logic [31:0] trap_tval,
    input  logic        mret,          // 本拍执行 mret
    output logic [31:0] mtvec,
    output logic [31:0] mepc,
    // ── 中断 ──
    input  logic        irq_timer,     // 定时器的中断请求
    output logic        irq_pending    // 有中断在请求，而且允许响应
);
    logic        mie, mpie;            // mstatus 里的两位
    logic        mtie;                 // mie 里的一位
    logic [31:0] mscratch, mcause, mtval;

    logic [31:0] mstatus, mie_reg, mip;
    assign mstatus = {19'b0, 2'b11, 3'b0, mpie, 3'b0, mie, 3'b0};      // 第 12:11 位 MPP 恒为 11：只有机器模式
    assign mie_reg = {24'b0, mtie, 7'b0};
    assign mip     = {24'b0, irq_timer, 7'b0};

    assign irq_pending = mie && mtie && irq_timer;

    // 读
    logic known;
    always_comb begin
        known = 1'b1;
        case (addr)
            12'h300: rdata = mstatus;
            12'h301: rdata = 32'h4000_0100;                            // misa：RV32I
            12'h304: rdata = mie_reg;
            12'h305: rdata = mtvec;
            12'h340: rdata = mscratch;
            12'h341: rdata = mepc;
            12'h342: rdata = mcause;
            12'h343: rdata = mtval;
            12'h344: rdata = mip;
            12'hF11, 12'hF12, 12'hF13, 12'hF14: rdata = 32'd0;         // 厂商、架构、实现、核的编号
            default: begin rdata = 32'd0; known = 1'b0; end
        endcase
    end
    assign bad = !known || (wen && addr[11:10] == 2'b11);              // 地址最高两位是 11 的 CSR 只读

    // 写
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
            mie      <= 1'b0;
            mpie     <= 1'b0;
            mtie     <= 1'b0;
            mtvec    <= 32'd0;
            mscratch <= 32'd0;
            mepc     <= 32'd0;
            mcause   <= 32'd0;
            mtval    <= 32'd0;
        end else if (trap) begin
            // 进入陷入：记下从哪里来、为什么来，同时把中断关掉
            mpie   <= mie;
            mie    <= 1'b0;
            mepc   <= trap_pc;                                         // 指令的地址总是 4 的倍数
            mcause <= trap_cause;
            mtval  <= trap_tval;
        end else if (mret) begin
            // 返回：把中断开关恢复成陷入之前的样子
            mie  <= mie;
            mpie <= 1'b1;
        end else if (commit && wen && !bad) begin
            case (addr)
                12'h300: begin mie <= wdata[3]; mpie <= wdata[7]; end
                12'h304: mtie     <= wdata[7];
                12'h305: mtvec    <= {wdata[31:2], 2'b00};
                12'h340: mscratch <= wdata;
                12'h341: mepc     <= {wdata[31:2], 2'b00};
                12'h342: mcause   <= wdata;
                12'h343: mtval    <= wdata;
                default: ;                                             // misa、mip：写了也不变
            endcase
        end
    end
endmodule
