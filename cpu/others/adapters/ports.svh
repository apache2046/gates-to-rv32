    // 每个转接头对外都是这一组端口，测试台只认它。名字从处理器这边看：req 是它发出的请求。
    //
    // 规矩（和 Ibex 的总线一样）：req 与 gnt 同时为 1 的那个周期，请求被收下；
    // 之后某个周期 rvalid 为 1，应答到了。应答的次序和请求的次序相同，写也有应答。
    input  logic        clk,
    input  logic        rst,                    // 高电平有效，持续 8 个周期
    // 取指口：只读，总是整字
    output logic        i_req,
    input  logic        i_gnt,
    output logic [31:0] i_addr,
    input  logic        i_rvalid,
    input  logic [31:0] i_rdata,
    // 访存口
    output logic        d_req,
    input  logic        d_gnt,
    output logic [31:0] d_addr,                 // 只有高 30 位作数，具体是哪几个字节看 d_be
    output logic        d_we,
    output logic [3:0]  d_be,
    output logic [31:0] d_wdata,
    input  logic        d_rvalid,
    input  logic [31:0] d_rdata
`ifdef RETIRE
    // 退休口：只给仿真用，综合时没有
    ,
    output logic        ret_valid,              // 这个周期报告一条指令
    output logic [31:0] ret_pc,
    output logic [31:0] ret_insn,
    output logic [4:0]  ret_rd,                 // 没有写寄存器就是 0
    output logic [31:0] ret_rd_data
`endif
