// 由 alt/make.py 从 core_pipe.sv 生成：分支和跳转改在 ID 段判定，其余完全相同。
// 五级流水的 RV32I 处理器：取指 IF → 译码 ID → 执行 EX → 访存 MEM → 写回 WB。
// 对外的端口和单周期的 core_single 完全相同，存储器的约定也一样：给出地址，当个周期读到数据；写在时钟沿生效。
//
// 四个开关分别打开对付 hazard 的手段。全关时是一条“朴素”的流水线，只有互不相关的指令能跑对；
// 全开才是完整的处理器：
//   FORWARD  forwarding（前递）：要用的值还没写回寄存器堆时，直接从后面的级间寄存器里拿
//   STALL    stall（停顿）：取数指令的下一条就要用它的结果时，让后一条等一个周期
//   FLUSH    flush（冲刷）：分支成立或跳转时，作废已经取进来的后两条指令
//   BYPASS   寄存器堆在同一个周期里“先写后读”。不单独设置时跟着 FORWARD 走
module core_pipe #(
    parameter logic [31:0] RESET_PC = 32'h0000_0000,     // 复位之后从哪个地址开始取指
    parameter bit          FORWARD  = 1'b1,
    parameter bit          STALL    = 1'b1,
    parameter bit          FLUSH    = 1'b1,
    parameter bit          BYPASS   = FORWARD
) (
    input  logic        clk,
    input  logic        rst,
    // 取指口
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    // 访存口
    output logic [31:0] dmem_addr,
    output logic        dmem_re,       // 这个周期要读
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,    // 这个周期要写哪几个字节，全 0 就是不写
    input  logic [31:0] dmem_rdata,
    // 状态
    output logic        halt,          // ebreak 走到了 WB
    output logic        illegal,       // 不认识的指令走到了 WB
    // 退休口：走完 WB 的那条指令读了什么、写了什么（只给测试台看）
    output rv_pkg::retire_t ret
);
    // ───────────────────────── 四组级间寄存器 ─────────────────────────
    // 每一组都带着 valid：为 0 表示这一段现在是个 bubble（气泡），里面没有指令。
    // bubble 的每一位都是 0，所以它什么也不会做
    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;
        logic [31:0]     insn;
    } if_id_t;

    typedef struct packed {
        logic            valid;
        logic [31:0]     pc;
        rv_pkg::ctrl_t   ctrl;        // 译码器给出的控制信号，跟着指令一起往后走
        logic [4:0]      rd;          // 三个寄存器的编号和 funct3：EX 要用，或者要接着往后带
        logic [4:0]      rs1;
        logic [4:0]      rs2;
        logic [2:0]      funct3;
        logic [31:0]     imm;
        logic [31:0]     rs1_data;    // 在 ID 段从寄存器堆读到的值，可能已经过时
        logic [31:0]     rs2_data;
        logic [31:0]     insn;        // 只给退休记录用，综合时会被删掉
        logic [31:0]     next_pc;     // 同上：在 ID 段就知道下一条去哪里了
    } id_ex_t;

    typedef struct packed {
        logic            valid;
        rv_pkg::ctrl_t   ctrl;
        logic [4:0]      rd;
        logic [2:0]      funct3;      // 访存的宽度和符号
        logic [31:0]     result;      // 运算结果或访存地址；对 jal / jalr 是返回地址 pc + 4
        logic [31:0]     store_data;  // 存数指令要写出去的值
        rv_pkg::retire_t ret;         // 退休记录，边走边填；同样只为验证服务
    } ex_mem_t;

    typedef struct packed {
        logic            valid;
        rv_pkg::ctrl_t   ctrl;
        logic [4:0]      rd;
        logic [31:0]     wb_data;     // 要写进寄存器堆的值
        rv_pkg::retire_t ret;
    } mem_wb_t;

    if_id_t  if_id;
    id_ex_t  id_ex;
    ex_mem_t ex_mem;
    mem_wb_t mem_wb;

    // 对付 hazard 用到的信号，怎样算出来的在文件末尾
    logic        stall;               // ID 段的指令要等一个周期：PC、IF/ID 不动，往 EX 送一个 bubble
    logic [1:0]  kill;                // 作废：kill[1] 是 IF 段的那条，kill[0] 是 ID 段的那条
    logic        redirect;            // ID 段决定改变 PC
    logic [31:0] target;              // 改到哪里

    // ───────────────────────── IF：取指 ─────────────────────────
    logic [31:0] pc;
    logic        stopped;             // 已经遇到 ebreak 或不认识的指令：不再取新的

    always_ff @(posedge clk) begin
        if (rst)                      pc <= RESET_PC;
        else if (redirect)            pc <= target;
        else if (!stall && !stopped)  pc <= pc + 32'd4;
    end
    assign imem_addr = pc;

    always_ff @(posedge clk) begin
        if (rst || kill[1]) begin
            if_id <= '0;                                  // bubble
        end else if (!stall) begin
            if_id.valid <= !stopped;
            if_id.pc    <= pc;
            if_id.insn  <= imem_rdata;
        end
    end

    // ───────────────────────── ID：译码、读寄存器 ─────────────────────────
    rv_pkg::ctrl_t dec_ctrl, id_ctrl;
    logic [31:0]   id_imm, id_rs1_data, id_rs2_data;
    logic [4:0]    id_rs1, id_rs2;

    decoder u_dec (.insn (if_id.insn), .ctrl (dec_ctrl), .imm (id_imm));

    assign id_rs1 = if_id.insn[19:15];
    assign id_rs2 = if_id.insn[24:20];

    // 不认识的指令什么也不许做：其余的控制信号全部清零，只带着 illegal 这一位往后走
    always_comb begin
        id_ctrl = dec_ctrl;
        if (dec_ctrl.illegal) begin
            id_ctrl         = '0;
            id_ctrl.illegal = 1'b1;
        end
    end

    // ── 分支在这里就要判定，所以操作数也要在这里就拿到新值 ──
    // 前 1 条的结果还在 EX 里算：来不及，只能 stall。前 2 条的在 EX/MEM 里：forwarding。
    // 前 3 条的正在写寄存器堆：先写后读
    logic [31:0] br_a, br_b, br_target;
    logic        br_eq, br_lt, br_ltu, br_cond, ex_stop;
    logic        br_new;                   // EX/MEM 里有没有刚算好的结果
    assign br_new = FORWARD && ex_mem.valid && ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0;
    assign br_a   = (br_new && ex_mem.rd == id_rs1) ? ex_mem.result : id_rs1_data;
    assign br_b   = (br_new && ex_mem.rd == id_rs2) ? ex_mem.result : id_rs2_data;
    assign br_eq  = (br_a == br_b);
    assign br_lt  = ($signed(br_a) < $signed(br_b));
    assign br_ltu = (br_a < br_b);
    always_comb begin
        case (if_id.insn[14:12])
            3'b000:  br_cond = br_eq;          // beq
            3'b001:  br_cond = !br_eq;         // bne
            3'b100:  br_cond = br_lt;          // blt
            3'b101:  br_cond = !br_lt;         // bge
            3'b110:  br_cond = br_ltu;         // bltu
            default: br_cond = !br_ltu;        // bgeu
        endcase
    end
    // ALU 在下一段，目标地址要另用一个加法器
    assign br_target = (id_ctrl.jalr ? br_a : if_id.pc) + id_imm;
    assign target    = {br_target[31:1], br_target[0] && !id_ctrl.jalr};
    assign redirect  = if_id.valid && !stall && !ex_stop
                       && (id_ctrl.jump || (id_ctrl.branch && br_cond));

    // 注意写口：接的是 WB 段，也就是三个周期之前从 ID 走过去的那条指令
    regfile #(.BYPASS (BYPASS)) u_regs (
        .clk,
        .we     (mem_wb.valid && mem_wb.ctrl.reg_we),
        .waddr  (mem_wb.rd),
        .wdata  (mem_wb.wb_data),
        .raddr1 (id_rs1), .rdata1 (id_rs1_data),
        .raddr2 (id_rs2), .rdata2 (id_rs2_data)
    );

    always_ff @(posedge clk) begin
        if (rst || kill[0] || stall || !if_id.valid) begin
            id_ex <= '0;                                  // bubble
        end else begin
            id_ex.valid    <= 1'b1;
            id_ex.pc       <= if_id.pc;
            id_ex.ctrl     <= id_ctrl;
            id_ex.rd       <= if_id.insn[11:7];
            id_ex.rs1      <= id_rs1;
            id_ex.rs2      <= id_rs2;
            id_ex.funct3   <= if_id.insn[14:12];
            id_ex.imm      <= id_imm;
            id_ex.rs1_data <= id_rs1_data;
            id_ex.rs2_data <= id_rs2_data;
            id_ex.insn     <= if_id.insn;
            id_ex.next_pc  <= redirect ? target : if_id.pc + 32'd4;
        end
    end

    // ───────────────────────── EX：执行 ─────────────────────────
    logic [31:0] ex_rs1_data, ex_rs2_data;     // 真正用的操作数：该 forwarding 的已经换成新值
    logic [31:0] alu_a, alu_b, alu_y, ex_pc4;

    assign ex_pc4 = id_ex.pc + 32'd4;

    // forwarding：离得最近的那条最新，所以 MEM 段优先于 WB 段
    logic fwd1_mem, fwd1_wb, fwd2_mem, fwd2_wb;
    assign fwd1_mem = FORWARD && ex_mem.valid && ex_mem.ctrl.reg_we
                      && ex_mem.rd != 5'd0 && ex_mem.rd == id_ex.rs1;
    assign fwd1_wb  = FORWARD && mem_wb.valid && mem_wb.ctrl.reg_we
                      && mem_wb.rd != 5'd0 && mem_wb.rd == id_ex.rs1;
    assign fwd2_mem = FORWARD && ex_mem.valid && ex_mem.ctrl.reg_we
                      && ex_mem.rd != 5'd0 && ex_mem.rd == id_ex.rs2;
    assign fwd2_wb  = FORWARD && mem_wb.valid && mem_wb.ctrl.reg_we
                      && mem_wb.rd != 5'd0 && mem_wb.rd == id_ex.rs2;

    assign ex_rs1_data = fwd1_mem ? ex_mem.result : fwd1_wb ? mem_wb.wb_data : id_ex.rs1_data;
    assign ex_rs2_data = fwd2_mem ? ex_mem.result : fwd2_wb ? mem_wb.wb_data : id_ex.rs2_data;

    assign alu_a = (id_ex.ctrl.a_sel == rv_pkg::A_PC)   ? id_ex.pc  :
                   (id_ex.ctrl.a_sel == rv_pkg::A_ZERO) ? 32'd0     : ex_rs1_data;
    assign alu_b = (id_ex.ctrl.b_sel == rv_pkg::B_IMM)  ? id_ex.imm : ex_rs2_data;

    alu u_alu (
        .a (alu_a), .b (alu_b), .op (alu_pkg::alu_op_t'(id_ex.ctrl.alu_op)), .y (alu_y)
    );

    assign ex_stop  = id_ex.valid && (id_ex.ctrl.halt || id_ex.ctrl.illegal);

    always_ff @(posedge clk) begin
        if (rst)          stopped <= 1'b0;
        else if (ex_stop) stopped <= 1'b1;
    end

    always_ff @(posedge clk) begin
        if (rst) begin
            ex_mem <= '0;
        end else begin
            ex_mem.valid      <= id_ex.valid;
            ex_mem.ctrl       <= id_ex.ctrl;
            ex_mem.rd         <= id_ex.rd;
            ex_mem.funct3     <= id_ex.funct3;
            ex_mem.result     <= (id_ex.ctrl.wb_sel == rv_pkg::WB_PC4) ? ex_pc4 : alu_y;
            ex_mem.store_data <= ex_rs2_data;
            // 退休记录的前一半：到 EX 才知道读到了什么、下一条去哪里
            ex_mem.ret          <= '0;
            ex_mem.ret.pc       <= id_ex.pc;
            ex_mem.ret.insn     <= id_ex.insn;
            ex_mem.ret.next_pc  <= ex_stop ? id_ex.pc : id_ex.next_pc;
            ex_mem.ret.rs1      <= id_ex.ctrl.uses_rs1 ? id_ex.rs1 : 5'd0;
            ex_mem.ret.rs1_data <= id_ex.ctrl.uses_rs1 ? ex_rs1_data : 32'd0;
            ex_mem.ret.rs2      <= id_ex.ctrl.uses_rs2 ? id_ex.rs2 : 5'd0;
            ex_mem.ret.rs2_data <= id_ex.ctrl.uses_rs2 ? ex_rs2_data : 32'd0;
        end
    end

    // ───────────────────────── MEM：访存 ─────────────────────────
    logic [31:0] load_data, mem_wb_data, size_bits;
    logic [3:0]  size;                         // 访存的宽度：1、2 或 4 个字节
    logic        mem_load, mem_store;

    assign mem_load  = ex_mem.valid && ex_mem.ctrl.mem_re;
    assign mem_store = ex_mem.valid && ex_mem.ctrl.mem_we;

    lsu u_lsu (
        .offset     (ex_mem.result[1:0]),
        .funct3     (ex_mem.funct3),
        .we         (mem_store),
        .store_data (ex_mem.store_data),
        .wstrb      (dmem_wstrb),
        .wdata      (dmem_wdata),
        .rdata      (dmem_rdata),
        .load_data
    );
    assign dmem_addr   = {ex_mem.result[31:2], 2'b00};
    assign dmem_re     = mem_load;
    assign mem_wb_data = (ex_mem.ctrl.wb_sel == rv_pkg::WB_MEM) ? load_data : ex_mem.result;

    assign size      = (ex_mem.funct3[1:0] == 2'b00) ? 4'b0001 :
                       (ex_mem.funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign size_bits = {{8{size[3]}}, {8{size[2]}}, {8{size[1]}}, {8{size[0]}}};

    always_ff @(posedge clk) begin
        if (rst) begin
            mem_wb <= '0;
        end else begin
            mem_wb.valid   <= ex_mem.valid;
            mem_wb.ctrl    <= ex_mem.ctrl;
            mem_wb.rd      <= ex_mem.rd;
            mem_wb.wb_data <= mem_wb_data;
            // 退休记录的后一半：到 MEM 才知道写了什么、存储器里读到了什么
            mem_wb.ret <= ex_mem.ret;
            if (ex_mem.ctrl.reg_we && ex_mem.rd != 5'd0) begin
                mem_wb.ret.rd      <= ex_mem.rd;
                mem_wb.ret.rd_data <= mem_wb_data;
            end
            if (mem_load) begin
                mem_wb.ret.mem_addr  <= ex_mem.result;
                mem_wb.ret.mem_rmask <= size;
                mem_wb.ret.mem_rdata <= (dmem_rdata >> {ex_mem.result[1:0], 3'b000})
                                        & size_bits;
            end
            if (mem_store) begin
                mem_wb.ret.mem_addr  <= ex_mem.result;
                mem_wb.ret.mem_wmask <= size;
                mem_wb.ret.mem_wdata <= ex_mem.store_data & size_bits;
            end
        end
    end

    // ───────────────────────── WB：写回 ─────────────────────────
    // 寄存器堆的写口在上面 ID 段的例化里。指令走到这里才算“执行完”
    assign halt    = mem_wb.valid && mem_wb.ctrl.halt;
    assign illegal = mem_wb.valid && mem_wb.ctrl.illegal;

    always_comb begin
        ret       = mem_wb.ret;
        ret.valid = mem_wb.valid && !mem_wb.ctrl.illegal;
    end

    // ───────────────────────── 对付 hazard ─────────────────────────
    // stall：EX 段是一条取数指令，而 ID 段的指令马上要用它的结果。
    // 数据到 MEM 段的末尾才有，forwarding 来不及
    logic load_use;
    assign load_use = id_ex.valid && id_ex.ctrl.mem_re && id_ex.rd != 5'd0
                      && ((id_ctrl.uses_rs1 && id_rs1 == id_ex.rd) ||
                          (id_ctrl.uses_rs2 && id_rs2 == id_ex.rd));
    // 分支和 jalr 在 ID 段就要用操作数：前 1 条不管是什么，结果都还没出来；
    // 前 2 条如果是取数，数据也还在路上
    logic early, wait_ex, wait_mem;
    assign early    = id_ctrl.branch || id_ctrl.jalr;
    assign wait_ex  = id_ex.valid && id_ex.ctrl.reg_we && id_ex.rd != 5'd0
                      && ((id_ctrl.uses_rs1 && id_rs1 == id_ex.rd) ||
                          (id_ctrl.uses_rs2 && id_rs2 == id_ex.rd));
    assign wait_mem = ex_mem.valid && ex_mem.ctrl.mem_re && ex_mem.rd != 5'd0
                      && ((id_ctrl.uses_rs1 && id_rs1 == ex_mem.rd) ||
                          (id_ctrl.uses_rs2 && id_rs2 == ex_mem.rd));
    assign stall    = STALL && if_id.valid && (load_use || (early && (wait_ex || wait_mem)));

    // flush：分支自己还在 ID，它后面只跟进来一条（在 IF）。
    // ebreak 仍然在 EX 段处理，后面是两条
    assign kill     = {(FLUSH && redirect) || ex_stop, ex_stop};
endmodule
