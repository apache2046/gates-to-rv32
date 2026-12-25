// 一个小的形式验证环境：指令和读到的数据是输入，由求解器任意取值。
// 检查三件事：每条指令的效果都和 rv_spec 一致；取指地址永远对齐；总线上真的写了该写的字节。
module fv_align (
    input logic        clk,
    input logic        rst,
    input logic [31:0] imem_rdata,
    input logic [31:0] dmem_rdata
);
    logic [31:0]     imem_addr, dmem_addr, dmem_wdata;
    logic [3:0]      dmem_wstrb;
    logic            dmem_re, halt, illegal;
    rv_pkg::retire_t ret;
    core_single dut (.*);

    logic started = 1'b0;                              // 从复位开始
    always_ff @(posedge clk) started <= 1'b1;
    always @(posedge clk) if (!started) assume (rst);

    // ── 规范：照这条指令和它读到的值，应该有什么效果（名字都以 s_ 开头）──
    logic        s_legal;
    logic [4:0]  s_rd;
    logic [31:0] s_rd_data, s_next_pc, s_mem_addr, s_mem_wdata;
    logic [3:0]  s_rmask, s_wmask;                     // 读、写几个字节：0001、0011 或 1111
    rv_spec spec (
        .pc (ret.pc), .insn (ret.insn), .mem_rdata (ret.mem_rdata),
        .rs1_data (ret.rs1_data), .rs2_data (ret.rs2_data),
        .legal (s_legal), .halt (), .uses_rs1 (), .uses_rs2 (),
        .rd (s_rd), .rd_data (s_rd_data), .next_pc (s_next_pc),
        .mem_addr (s_mem_addr), .mem_rmask (s_rmask), .mem_wmask (s_wmask), .mem_wdata (s_mem_wdata)
    );

    // ── 前提：程序不做未对齐的访存，也不跳到未对齐的地址。没有异常机制的处理器报告不了这种错 ──
    always @(posedge clk) if (!rst && ret.valid) begin
        // 只用程序那一侧的东西：规范照指令和寄存器的值算出来的地址，不用处理器自己报告的
        assume (!((s_rmask[1] || s_wmask[1]) && s_mem_addr[0]));             // 半字和字：偶数
        assume (!((s_rmask[3] || s_wmask[3]) && s_mem_addr[1:0] != 2'b00));  // 字：4 的倍数；字节不限
        assume (s_next_pc[1:0] == 2'b00);
    end

    // ── 检查 ──
    logic [31:0] bus_wdata;                            // 总线上那几个字节，移回最低位
    assign bus_wdata = (dmem_wdata >> {s_mem_addr[1:0], 3'b000})
                       & {{8{s_wmask[3]}}, {8{s_wmask[2]}}, {8{s_wmask[1]}}, {8{s_wmask[0]}}};
    always @(posedge clk) if (!rst && ret.valid) begin
        a_legal:   assert (s_legal);
        a_rd:      assert (ret.rd == s_rd && ret.rd_data == s_rd_data);
        a_next_pc: assert (ret.next_pc == s_next_pc);
        a_pc:      assert (ret.pc[1:0] == 2'b00);
        a_bus:     assert (dmem_wstrb == (s_wmask << s_mem_addr[1:0]) && bus_wdata == s_mem_wdata);
    end
endmodule
