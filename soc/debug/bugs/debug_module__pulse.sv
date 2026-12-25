// 故意写错的版本：haltreq 只举一个周期
// Debug Module：调试器通过 DMI 读写这里的寄存器，它再去指挥处理器。照 RISC-V 调试规范 1.0 的第 3 章。
//   停、跑、复位        dmcontrol（10）、dmstatus（11）
//   抽象命令            command（17）、abstractcs（16）、abstractauto（18）、data0、data1（04、05）
//   不停机读写内存      sbcs（38）、sbaddress0（39）、sbdata0（3c），在 debug_sba.sv 里
// 只管一颗处理器，所以没有 hartsel。没有 Program Buffer：寄存器、CSR、存储器都能用抽象命令读写，用不着它。
// 没有实现的寄存器读出来是 0，写了没有反应（规范要求这样）。
module debug_module (
    input  logic               clk,
    input  logic               rst,                 // 上电复位。系统复位（ndmreset）的时候，这里要保持工作
    output logic               ndmreset,            // 调试器要求复位除了调试模块以外的整个系统
    // DMI：只在 dmi_valid 的那个周期起作用；读的结果在同一个周期给出来
    input  logic               dmi_valid,
    input  logic               dmi_write,
    input  logic [6:0]         dmi_addr,
    input  logic [31:0]        dmi_wdata,
    output logic [31:0]        dmi_rdata,
    // 处理器的调试口，含义见 cpu/sys/rtl/debug.sv
    output logic               dbg_haltreq,
    output logic               dbg_resumereq,
    input  logic               dbg_halted,
    output logic               dbg_cmd_valid,
    input  logic               dbg_cmd_ready,
    output sys_pkg::dbg_cmd_t  dbg_cmd,
    input  logic               dbg_rsp_valid,
    input  logic [31:0]        dbg_rsp_data,
    input  logic               dbg_rsp_err,
    // 不停机读写内存用的总线主口
    output mbus_pkg::req_t     m_req,
    input  mbus_pkg::rsp_t     m_rsp
);
    localparam logic [6:0] DATA0 = 7'h04, DATA1 = 7'h05, DMCONTROL = 7'h10, DMSTATUS = 7'h11,
                           ABSTRACTCS = 7'h16, COMMAND = 7'h17, ABSTRACTAUTO = 7'h18, HALTSUM0 = 7'h40;
    logic wr;
    assign wr = dmi_valid && dmi_write;

    logic        dmactive;                          // 0：调试模块自己处在复位里，除了这一位什么都不认
    logic        busy;                              // 有一条抽象命令正在执行

    // ───────────────────────── 停、跑、复位 ─────────────────────────
    logic wr_control, resuming, resumeack, havereset;
    assign wr_control = wr && dmi_addr == DMCONTROL;
    always_ff @(posedge clk) begin
        dbg_resumereq <= 1'b0;
        dbg_haltreq   <= 1'b0;
        if (rst)             dmactive <= 1'b0;
        else if (wr_control) dmactive <= dmi_wdata[0];

        if (rst || !dmactive) begin
            dbg_haltreq <= 1'b0;
            ndmreset    <= 1'b0;
            resuming    <= 1'b0;
            resumeack   <= 1'b0;
        end else begin
            if (wr_control) ndmreset <= dmi_wdata[1];
            if (wr_control && !busy) begin          // 命令执行到一半，不许改停和跑
                dbg_haltreq <= dmi_wdata[31];
                if (dmi_wdata[30] && !dmi_wdata[31] && dbg_halted) begin
                    dbg_resumereq <= 1'b1;
                    resuming      <= 1'b1;
                    resumeack     <= 1'b0;
                end
            end
            // 单步的时候，处理器放开以后几个周期就又停下了，调试器来看时 halted 已经是 1。
            // 它靠 resumeack 知道“确实走过了”，所以要由这里替它盯着
            if (resuming && !dbg_halted) begin
                resuming  <= 1'b0;
                resumeack <= 1'b1;
            end
        end

        // 处理器复位过，而调试器还不知道：断点、单步的设置都没了，要提醒它
        if (rst || ndmreset)                                   havereset <= 1'b1;
        else if (wr_control && dmi_wdata[28] && !busy)         havereset <= 1'b0;
    end

    logic running, halted;                          // 复位期间两样都不是，叫作“不在”（unavail）
    assign halted  = dbg_halted && !ndmreset;
    assign running = !dbg_halted && !ndmreset;

    // ───────────────────────── 抽象命令 ─────────────────────────
    // 往 command 里写一个数，就是让处理器做一件事：参数和结果放在 data0、data1 里
    localparam logic [2:0] E_NONE = 3'd0, E_BUSY = 3'd1, E_UNSUPPORTED = 3'd2, E_EXCEPTION = 3'd3, E_STATE = 3'd4, E_BUS = 3'd5;
    typedef enum logic [1:0] {IDLE, CHECK, ISSUE, WAIT} cmd_state_t;
    cmd_state_t  state;
    logic [31:0] command, data0, data1;
    logic [2:0]  cmderr;
    logic [1:0]  autoexec;                          // 第 i 位为 1：读写一次 data<i>，就把 command 再执行一遍
    assign busy = state != IDLE;

    logic hit_data0, hit_data1, start, collide;
    assign hit_data0 = dmi_valid && dmi_addr == DATA0;
    assign hit_data1 = dmi_valid && dmi_addr == DATA1;
    assign start     = !busy && cmderr == E_NONE        // 上一条出过错，后面的一律不执行，直到调试器把 cmderr 清掉
                       && ((wr && dmi_addr == COMMAND) || (hit_data0 && autoexec[0]) || (hit_data1 && autoexec[1]));
    assign collide   = busy && (hit_data0 || hit_data1
                       || (wr && (dmi_addr == COMMAND || dmi_addr == ABSTRACTCS || dmi_addr == ABSTRACTAUTO)));

    // 命令的各个字段。不认识的一律报 2，不许装作做过了
    logic        is_reg, is_mem, known, transfer, is_gpr, is_csr, cmd_write, postinc;
    logic [1:0]  size;
    assign is_reg    = command[31:24] == 8'd0;
    assign is_mem    = command[31:24] == 8'd2;
    assign transfer  = is_mem || command[17];
    assign cmd_write = command[16];
    assign postinc   = is_mem && command[19];
    assign size      = command[21:20];
    assign known     = is_reg ? command[23] == 1'b0 && command[19:18] == 2'b00 && (!command[17] || command[22:20] == 3'd2)
                              : is_mem && command[22:20] <= 3'd2 && command[18:17] == 2'b00 && command[15:0] == 16'd0;
    assign is_csr    = command[15:12] == 4'h0;
    assign is_gpr    = command[15:5] == 11'h080;

    always_comb begin
        dbg_cmd.write = cmd_write;
        dbg_cmd.size  = size;
        dbg_cmd.wdata = data0;
        if (is_mem) begin
            dbg_cmd.kind = sys_pkg::DBG_MEM;
            dbg_cmd.addr = data1;
        end else if (is_gpr) begin
            dbg_cmd.kind = sys_pkg::DBG_GPR;
            dbg_cmd.addr = {27'd0, command[4:0]};
        end else begin
            dbg_cmd.kind = sys_pkg::DBG_CSR;
            dbg_cmd.addr = {20'd0, command[11:0]};
        end
    end
    assign dbg_cmd_valid = state == ISSUE;

    // 这个周期里命令结束没有，结局是什么
    logic       finish;
    logic [2:0] outcome;
    always_comb begin
        finish  = 1'b0;
        outcome = E_NONE;
        case (state)
            CHECK: begin
                finish = 1'b1;
                if (!known)                                outcome = E_UNSUPPORTED;
                else if (transfer && !halted)              outcome = E_STATE;
                else if (is_reg && transfer && !is_gpr && !is_csr) outcome = E_EXCEPTION;     // 没有这个寄存器
                else finish = !transfer;
            end
            WAIT: begin
                finish = dbg_rsp_valid;
                if (dbg_rsp_err) outcome = is_mem ? E_BUS : E_EXCEPTION;
            end
            default: ;
        endcase
        if (busy && ndmreset) begin                 // 处理器被复位了，等不到应答
            finish  = 1'b1;
            outcome = E_STATE;
        end
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
        end else if (finish) begin
            state <= IDLE;
        end else begin
            case (state)
                IDLE:    if (start) state <= CHECK;
                CHECK:   state <= ISSUE;
                ISSUE:   if (dbg_cmd_ready) state <= WAIT;
                default: ;
            endcase
        end

        if (rst || !dmactive) begin
            cmderr   <= E_NONE;
            autoexec <= 2'b00;
            command  <= 32'd0;
            data0    <= 32'd0;
            data1    <= 32'd0;
        end else begin
            if (wr && !busy)
                case (dmi_addr)
                    DATA0:        data0    <= dmi_wdata;
                    DATA1:        data1    <= dmi_wdata;
                    ABSTRACTCS:   cmderr   <= cmderr & ~dmi_wdata[10:8];                      // 写 1 清掉
                    COMMAND:      if (cmderr == E_NONE) command <= dmi_wdata;
                    ABSTRACTAUTO: autoexec <= dmi_wdata[1:0];
                    default: ;
                endcase
            if (cmderr == E_NONE && collide)      cmderr <= E_BUSY;     // 等不及：这一次读写不算数，让调试器知道
            else if (cmderr == E_NONE && finish)  cmderr <= outcome;
            if (state == WAIT && finish && outcome == E_NONE) begin
                if (!cmd_write) data0 <= dbg_rsp_data;
                if (postinc)    data1 <= data1 + (32'd1 << size);
            end
        end
    end

    // ───────────────────────── 不停机读写内存 ─────────────────────────
    logic [31:0] sba_rdata;
    debug_sba u_sba (
        .clk, .rst, .active(dmactive), .bus_rst(ndmreset), .dmi_valid, .dmi_write, .dmi_addr, .dmi_wdata, .dmi_rdata(sba_rdata), .m_req, .m_rsp
    );

    // ───────────────────────── 读 ─────────────────────────
    always_comb begin
        case (dmi_addr)
            DATA0:        dmi_rdata = data0;
            DATA1:        dmi_rdata = data1;
            DMCONTROL:    dmi_rdata = {30'd0, ndmreset, dmactive};
            // 每种状态都有 any、all 两位，那是给很多颗处理器准备的；只有一颗，两位总是一样
            DMSTATUS:     dmi_rdata = {7'd0, ndmreset, 4'd0, {2{havereset}}, {2{resumeack}}, 2'b00, {2{ndmreset}}, {2{running}}, {2{halted}},
                                       1'b1, 3'd0, 4'd3};                   // 不需要口令；版本 3 就是规范 1.0
            ABSTRACTCS:   dmi_rdata = {3'd0, 5'd0, 11'd0, busy, 1'b0, cmderr, 4'd0, 4'd2};    // 没有 Program Buffer，两个 data
            ABSTRACTAUTO: dmi_rdata = {30'd0, autoexec};
            HALTSUM0:     dmi_rdata = {31'd0, halted};
            default:      dmi_rdata = sba_rdata;                            // 不归它管的地址，它给 0
        endcase
    end
endmodule
