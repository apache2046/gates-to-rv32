// 只为测试 unpack()：把两份退休记录打包成 retire_t 送出去。testbench 端见 pack_main.cpp。
// 成员的次序、宽度和 cpu/rtl/rv_pkg.sv 里的 retire_t 相同。
package pack_pkg;
    typedef struct packed {
        logic        valid;
        logic [31:0] pc;
        logic [31:0] insn;
        logic [31:0] next_pc;
        logic [4:0]  rs1;
        logic [31:0] rs1_data;
        logic [4:0]  rs2;
        logic [31:0] rs2_data;
        logic [4:0]  rd;
        logic [31:0] rd_data;
        logic [31:0] mem_addr;
        logic [3:0]  mem_rmask;
        logic [3:0]  mem_wmask;
        logic [31:0] mem_rdata;
        logic [31:0] mem_wdata;
        logic        trap;
        logic        intr;
        logic [31:0] cause;
    } retire_t;
endpackage

module pack_top (
    input  logic              which,
    output pack_pkg::retire_t ret
);
    always_comb begin
        ret = '0;
        if (!which) begin
            ret.valid     = 1'b1;
            ret.pc        = 32'h8000_1234;
            ret.insn      = 32'hdead_beef;
            ret.next_pc   = 32'h0123_4567;
            ret.rs1       = 5'd17;
            ret.rs1_data  = 32'h89ab_cdef;
            ret.rs2       = 5'd30;
            ret.rs2_data  = 32'hfedc_ba98;
            ret.rd        = 5'd9;
            ret.rd_data   = 32'h7654_3210;
            ret.mem_addr  = 32'h1000_0005;
            ret.mem_rmask = 4'b0011;
            ret.mem_wmask = 4'b1111;
            ret.mem_rdata = 32'h5555_aaaa;
            ret.mem_wdata = 32'hc3c3_3c3c;
            ret.trap      = 1'b1;
            ret.intr      = 1'b0;
            ret.cause     = 32'h8000_0007;
        end else begin
            ret.intr      = 1'b1;
            ret.rd        = 5'd31;
        end
    end
endmodule
