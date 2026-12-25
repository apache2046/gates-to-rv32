// 把 core_single 接到 riscv-formal：处理器放在中间，存储器的回答由求解器任意给，退休记录换成 RVFI 的名字。
// 模块名、端口和 RVFI_OUTPUTS 是 riscv-formal 约定的
module rvfi_wrapper (
    input clock,
    input reset,
    `RVFI_OUTPUTS
);
    (* keep *) rand reg [31:0] imem_rdata;           // 取到什么指令：任意
    (* keep *) rand reg [31:0] dmem_rdata;           // 读到什么数据：任意
    (* keep *) wire [31:0] imem_addr, dmem_addr, dmem_wdata;
    (* keep *) wire [3:0]  dmem_wstrb;
    (* keep *) wire        dmem_re, halt, illegal;
    (* keep *) rv_pkg::retire_t ret;

    core_single dut (
        .clk (clock), .rst (reset), .imem_addr, .imem_rdata,
        .dmem_addr, .dmem_re, .dmem_wdata, .dmem_wstrb, .dmem_rdata, .halt, .illegal, .ret
    );

    // ── 一项一项对过去 ──
    reg [63:0] order = 64'd0;                        // 第几条指令：我们的记录里没有，在这里数
    always @(posedge clock)
        if (reset) order <= 64'd0;
        else if (ret.valid) order <= order + 64'd1;
    assign rvfi_valid     = ret.valid;
    assign rvfi_order     = order;
    assign rvfi_insn      = ret.insn;
    assign rvfi_trap      = ret.trap;
    assign rvfi_halt      = halt;
    assign rvfi_intr      = ret.intr;
    assign rvfi_mode      = 2'd3;                     // 只有 M 态
    assign rvfi_ixl       = 2'd1;                     // 32 位
    assign rvfi_rs1_addr  = ret.rs1;
    assign rvfi_rs1_rdata = ret.rs1_data;
    assign rvfi_rs2_addr  = ret.rs2;
    assign rvfi_rs2_rdata = ret.rs2_data;
    assign rvfi_rd_addr   = ret.rd;
    assign rvfi_rd_wdata  = ret.rd_data;
    assign rvfi_pc_rdata  = ret.pc;                   // 执行之前的 PC
    assign rvfi_pc_wdata  = ret.next_pc;              // 执行之后的 PC
    assign rvfi_mem_addr  = ret.mem_addr;
    assign rvfi_mem_rmask = ret.mem_rmask;
    assign rvfi_mem_wmask = ret.mem_wmask;
    assign rvfi_mem_rdata = ret.mem_rdata;
    assign rvfi_mem_wdata = ret.mem_wdata;

`ifdef CARELESS
    // 第一次写成了这样：next_pc 是处理器报告的结果。算错了目标的情形跟着被排除，永远查不出来
    always @* if (ret.valid) assume (ret.next_pc[1:0] == 2'b00);
`else
`ifndef MISALIGNED
    // 前提：程序不做未对齐的访存和跳转，这颗处理器没有异常机制，报告不了。
    // 只用程序那一侧的东西来说：指令，和它读到的寄存器
    wire [31:0] i   = ret.insn;
    wire [31:0] off = (i[6:0] == 7'h23) ? {{20{i[31]}}, i[31:25], i[11:7]} : {{20{i[31]}}, i[31:20]};
    wire [31:0] a   = ret.rs1_data + off;
    always @* if (ret.valid) begin
        if (i[6:0] == 7'h03 || i[6:0] == 7'h23)       // 访存：半字的地址是偶数，字的地址是 4 的倍数
            assume (i[13:12] == 2'b00 || (i[13:12] == 2'b01 && !a[0]) || a[1:0] == 2'b00);
        if (i[6:0] == 7'h67) assume (!a[1]);          // jalr 的目标（最低位本来就会清零）
        if (i[6:0] == 7'h6F) assume (!i[21]);         // jal 的偏移
        if (i[6:0] == 7'h63) assume (!i[8]);          // 条件分支的偏移
    end
`endif
`endif
endmodule
