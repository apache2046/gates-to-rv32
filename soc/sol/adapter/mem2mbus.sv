// 练习 adapter 的参考答案，和 alt/mem2mbus.sv 相同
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
    logic a_sent, w_sent;                                   // 这次访问的请求、写数据，已经被收下了
    assign a_valid   = mem_valid && !a_sent;
    assign a_addr    = mem_addr;
    assign a_write   = (mem_wstrb != 4'd0);
    assign a_len     = 8'd0;                                // 一次一个字
    assign w_valid   = mem_valid && a_write && !w_sent;
    assign w_data    = mem_wdata;
    assign w_strb    = mem_wstrb;
    assign w_last    = 1'b1;
    assign r_ready   = 1'b1;
    assign mem_ready = r_valid;                             // 响应来了，这次访问就完成了
    assign mem_rdata = r_data;

    always_ff @(posedge clk) begin
        if (rst || mem_ready) begin
            a_sent <= 1'b0;
            w_sent <= 1'b0;
        end else begin
            if (a_valid && a_ready) a_sent <= 1'b1;
            if (w_valid && w_ready) w_sent <= 1'b1;
        end
    end
endmodule
