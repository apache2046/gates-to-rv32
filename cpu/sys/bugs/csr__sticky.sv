// CSR 和 trap 状态。全部在 M 段读写：M 是提交点，走到这里的指令前面已经没有没做完的指令了，
// 所以读到的总是最新的，写下去立刻对后一条生效，不需要为 CSR 指令冲刷流水线。
module csr #(
    parameter bit M_EXT  = 1'b1,
    parameter bit A_EXT  = 1'b1,
    parameter bit C_EXT  = 1'b1,
    parameter bit U_MODE = 1'b1
) (
    input  logic        clk,
    input  logic        rst,
    // ── CSR 指令 ──
    input  logic [11:0] num,
    input  logic [1:0]  op,                     // 01 写，10 置位，11 清零（funct3 的低两位）
    input  logic        writes,                 // csrrs、csrrc 的源是 x0 时只读不写
    input  logic [31:0] src,
    input  logic        commit,                 // 这个周期真的执行
    output logic [31:0] rdata,
    output logic [31:0] wdata,                  // 要写进去的新值（debug.sv 里的几个 CSR 也用它）
    output logic        bad,                    // 没有这个 CSR、特权级不够，或者要写只读的
    input  logic        retire,                 // 提交了一条指令：minstret 加 1
    // ── 进入与返回 trap ──
    input  logic        trap,
    input  logic        trap_irq,               // 是中断，不是异常
    input  logic [3:0]  trap_cause,
    input  logic [31:1] trap_pc,
    input  logic [31:0] trap_tval,
    output logic [31:0] trap_vector,            // handler 的入口
    input  logic        mret,
    output logic [31:0] mepc,
    // ── 特权级；调试单元停住、恢复处理器时直接改它 ──
    output logic [1:0]  priv,
    output logic        tw,                     // mstatus.TW：U 态不许用 wfi
    input  logic        set_priv,
    input  logic [1:0]  new_priv,
    // ── 中断 ──
    input  logic        irq_software,
    input  logic        irq_timer,
    input  logic        irq_external,
    input  logic [63:0] mtime,
    output logic        irq_wake,               // 有打开的中断在请求（不看总开关）：叫醒 wfi
    output logic        irq_take,               // 而且现在就该响应
    output logic [3:0]  irq_cause
);
    logic        mie, mpie, mprv;               // mstatus 的几位
    logic [1:0]  mpp;
    logic [2:0]  ie, ip;                        // {外部, 定时器, 软件}：mie、mip 里真正存在的三位
    logic [31:0] mscratch, mcause, mtval;
    logic [31:2] mtvec_base;
    logic        mtvec_mode;                    // 1 = 向量模式
    logic [2:0]  mcounteren;
    logic [63:0] mcycle, minstret;

    // 把三位放到它们在 mie、mip 里的位置：11、7、3
    function automatic logic [31:0] irq_bits(input logic [2:0] v);
        irq_bits = {20'b0, v[2], 3'b0, v[1], 3'b0, v[0], 3'b0};
    endfunction

    // ───────────────────────── 读 ─────────────────────────
    logic        known, user_ok;
    logic [63:0] count;
    assign user_ok = priv == sys_pkg::PRIV_M || mcounteren[num[1:0]];   // U 态读计数器要先被允许
    always_comb begin
        case (num[1:0])
            2'd0:    count = mcycle;
            2'd1:    count = mtime;
            default: count = minstret;
        endcase
    end

    always_comb begin
        known = 1'b1;
        rdata = 32'd0;
        case (num)
            12'h300: rdata = {10'b0, tw, 3'b0, mprv, 4'b0, mpp, 3'b0, mpie, 3'b0, mie, 3'b0};
            12'h301: rdata = {11'b0100_0000_000, U_MODE, 7'b0, M_EXT, 3'b0, 1'b1, 5'b0, C_EXT,
                              1'b0, A_EXT};
            12'h304: rdata = irq_bits(ie);
            12'h305: rdata = {mtvec_base, 1'b0, mtvec_mode};
            12'h306: begin rdata = {29'b0, mcounteren}; known = U_MODE; end
            12'h30A: known = U_MODE;                                        // menvcfg：读出 0
            12'h310: ;                                                      // mstatush：读出 0
            12'h340: rdata = mscratch;
            12'h341: rdata = mepc;
            12'h342: rdata = mcause;
            12'h343: rdata = mtval;
            12'h344: rdata = irq_bits(ip);
            12'hB00: rdata = mcycle[31:0];
            12'hB80: rdata = mcycle[63:32];
            12'hB02: rdata = minstret[31:0];
            12'hB82: rdata = minstret[63:32];
            12'hC00, 12'hC01, 12'hC02: begin rdata = count[31:0];  known = user_ok; end
            12'hC80, 12'hC81, 12'hC82: begin rdata = count[63:32]; known = user_ok; end
            12'hF11, 12'hF12, 12'hF13, 12'hF14, 12'hF15: ;      // 厂商、架构、版本、核号、配置
            // mhpmcounter3 – 31（和高半）、mhpmevent3 – 31：规范要求存在，允许恒为 0
            default: known = (num[11:5] == 7'h58 || num[11:5] == 7'h5C || num[11:5] == 7'h19)
                             && num[4:0] >= 5'd3;
        endcase
    end
    // 编号的第 9:8 位是需要的特权级，第 11:10 位是 11 的只读
    assign bad = !known || num[9:8] > priv || (writes && num[11:10] == 2'b11);

    // ───────────────────────── 写 ─────────────────────────
    always_comb begin
        case (op)
            2'b10:   wdata = rdata | src;
            2'b11:   wdata = rdata & ~src;
            default: wdata = src;
        endcase
    end
    logic we;
    assign we = commit && writes && !bad;

    // 只有 M 和 U 两种特权级：写 11 得到 M，写别的都得到 U
    function automatic logic [1:0] legal_priv(input logic [1:0] p);
        legal_priv = (p == sys_pkg::PRIV_M || !U_MODE) ? sys_pkg::PRIV_M : sys_pkg::PRIV_U;
    endfunction

    // 状态的改变最多四种来源，同一个周期里只会有一种：trap、mret、调试单元、CSR 指令
    always_ff @(posedge clk) begin
        if (rst) begin
            priv       <= sys_pkg::PRIV_M;
            mie        <= 1'b0;
            mpie       <= 1'b0;
            mpp        <= sys_pkg::PRIV_M;
            mprv       <= 1'b0;
            tw         <= 1'b0;
            ie         <= 3'b0;
            mtvec_base <= '0;
            mtvec_mode <= 1'b0;
            mcounteren <= 3'b0;
            mscratch   <= 32'd0;                    // 规范没有规定这几个的初值；清零，每次都一样
            mepc       <= 32'd0;
            mcause     <= 32'd0;
            mtval      <= 32'd0;
        end else if (trap) begin                            // 记下从哪里来，关中断，进 M 态
            mpie   <= mie;
            mie    <= 1'b0;
            mpp    <= priv;
            priv   <= sys_pkg::PRIV_M;
            mepc   <= {trap_pc[31:2], trap_pc[1] && C_EXT, 1'b0};
            mcause <= {trap_irq, 27'b0, trap_cause};
            mtval  <= trap_tval;
        end else if (mret) begin                            // 倒过来
            mie  <= mpie;
            mpie <= 1'b1;
            priv <= mpp;
            mpp  <= legal_priv(sys_pkg::PRIV_U);
            if (mpp != sys_pkg::PRIV_M) mprv <= 1'b0;
        end else if (set_priv) begin
            priv <= legal_priv(new_priv);
            if (legal_priv(new_priv) != sys_pkg::PRIV_M) mprv <= 1'b0;
        end else if (we) begin
            case (num)
                12'h300: begin
                    mie  <= wdata[3];
                    mpie <= wdata[7];
                    mpp  <= legal_priv(wdata[12:11]);
                    mprv <= wdata[17] && U_MODE;
                    tw   <= wdata[21] && U_MODE;
                end
                12'h304: ie <= {wdata[11], wdata[7], wdata[3]};
                12'h305: begin mtvec_base <= wdata[31:2]; mtvec_mode <= wdata[0]; end
                12'h306: mcounteren <= wdata[2:0];
                12'h340: mscratch   <= wdata;
                12'h341: mepc       <= {wdata[31:2], wdata[1] && C_EXT, 1'b0};
                12'h342: mcause     <= wdata;
                12'h343: mtval      <= wdata;
                default: ;                                  // misa、mip……：可以写，但不起作用
            endcase
        end
    end

    // 计数器。写 minstret 的那条指令自己不再让它加 1
    always_ff @(posedge clk) begin
        if (rst) begin
            mcycle   <= 64'd0;
            minstret <= 64'd0;
        end else begin
            mcycle <= mcycle + 64'd1;
            if (retire) minstret <= minstret + 64'd1;
            if (we) begin
                case (num)
                    12'hB00: mcycle   <= {mcycle[63:32], wdata};
                    12'hB80: mcycle   <= {wdata, mcycle[31:0]};
                    12'hB02: minstret <= {minstret[63:32], wdata};
                    12'hB82: minstret <= {wdata, minstret[31:0]};
                    default: ;
                endcase
            end
        end
    end

    // ───────────────────────── 中断 ─────────────────────────
    // 先存一拍：这三根线来自别的模块，直接用会把它们的延迟算进提交点的关键路径
    always_ff @(posedge clk)
        ip <= rst ? 3'b0 : {irq_external, irq_timer, irq_software} | (ip & {3{!(trap && trap_irq)}});
    logic [2:0] active;
    assign active    = ip & ie;
    assign irq_wake  = active != 3'b0;
    // 在 U 态时，M 态的中断总是开着。优先级：外部、软件、定时器
    assign irq_take  = irq_wake && (mie || priv != sys_pkg::PRIV_M);
    assign irq_cause = active[2] ? sys_pkg::IRQ_EXTERNAL
                     : active[0] ? sys_pkg::IRQ_SOFTWARE : sys_pkg::IRQ_TIMER;

    // 向量模式下，编号 n 的中断进 base + 4n；异常总是进 base
    assign trap_vector = {mtvec_base + ((mtvec_mode && trap_irq) ? {26'b0, trap_cause} : 30'd0),
                          2'b00};
endmodule
