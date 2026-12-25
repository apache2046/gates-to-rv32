// 练习 adapter：下面这份在简单的情形下能用，但是不守 mbus 的规矩。改对它。
// 适配器：左边是最简单的存储器口，右边是 mbus。
//   左边  mem_valid 举起来以后，地址、数据保持不变，一直举到 mem_ready 为 1 的那个周期；mem_wstrb 全 0 是读
//   右边  请求、写数据、响应分成三段，各自只举到被收下为止，规矩见 rtl/mbus_pkg.sv
module mem2mbus (
    input  logic        clk,
    input  logic        rst,
    input  logic        mem_valid,
    output logic        mem_ready,
    input  logic [31:0] mem_addr,
    input  logic [31:0] mem_wdata,
    input  logic [3:0]  mem_wstrb,
    output logic [31:0] mem_rdata,
    output logic        a_valid,
    input  logic        a_ready,
    output logic [31:0] a_addr,
    output logic        a_write,
    output logic [7:0]  a_len,
    output logic        w_valid,
    input  logic        w_ready,
    output logic [31:0] w_data,
    output logic [3:0]  w_strb,
    output logic        w_last,
    input  logic        r_valid,
    output logic        r_ready,
    input  logic [31:0] r_data
);
    // TODO：请求、写数据、响应是三段，各走各的。请求被收下之后 a_valid 就该放下，写数据被收下之后 w_valid 就该放下，
    //       而 mem_valid 会一直举到整次访问做完。现在这样，它们三个从头到尾一起举着。
    assign a_valid   = mem_valid;
    assign a_addr    = mem_addr;
    assign a_write   = (mem_wstrb != 4'd0);
    assign a_len     = 8'd0;
    assign w_valid   = mem_valid && a_write;
    assign w_data    = mem_wdata;
    assign w_strb    = mem_wstrb;
    assign w_last    = 1'b1;
    assign r_ready   = 1'b1;
    assign mem_ready = r_valid;
    assign mem_rdata = r_data;

    logic unused;
    assign unused = &{1'b0, clk, rst, a_ready, w_ready};
endmodule
