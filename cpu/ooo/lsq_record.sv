// 一条访存指令的退休记录：只为验证服务，综合时整个去掉
module lsq_record (
    // verilator lint_off UNUSEDSIGNAL
    input  id_ex_t          x,
    // verilator lint_on UNUSEDSIGNAL
    input  logic            flt,           // 引发了异常，等于没有访存
    input  logic [31:0]     a,
    input  logic [31:0]     b,
    input  logic [31:0]     addr,
    input  logic [31:0]     raw,           // 取数：存储器给出的整个字
    output rv_pkg::retire_t ret
);
    logic [3:0]  size;
    logic [31:0] bits;
    assign size = (x.insn[13:12] == 2'b00) ? 4'b0001 : (x.insn[13:12] == 2'b01) ? 4'b0011 : 4'b1111;
    assign bits = {{8{size[3]}}, {8{size[2]}}, {8{size[1]}}, {8{size[0]}}};
    always_comb begin
        ret          = '0;
        ret.pc       = x.pc;
        ret.insn     = x.insn;
        ret.next_pc  = x.pc + 32'd4;
        ret.rs1      = x.insn[19:15];
        ret.rs1_data = a;
        if (x.ctrl.mem_we) begin
            ret.rs2      = x.insn[24:20];
            ret.rs2_data = b;
        end
        if (!flt) begin
            ret.mem_addr = addr;
            if (x.ctrl.mem_we) begin
                ret.mem_wmask = size;
                ret.mem_wdata = b & bits;
            end else begin
                ret.mem_rmask = size;
                ret.mem_rdata = (raw >> {addr[1:0], 3'b000}) & bits;
            end
        end
    end
endmodule
