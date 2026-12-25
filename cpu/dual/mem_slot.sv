// 一个槽的 MEM 段：查有没有异常，选出要写回的值，填完退休记录。
// 访存口、CSR、乘除部件都只有一份，放在外面；两个槽谁要用、能不能用，也由外面决定
module mem_slot #(
    parameter logic [31:0] RAM_BASE  = 32'h0000_0000,
    parameter logic [31:0] RAM_BYTES = 32'h0001_0000
) (
    // verilator lint_off UNUSEDSIGNAL
    input  ex_mem_t     x,                   // 这个槽里的指令（pc、csr_addr 由外面用）
    // verilator lint_on UNUSEDSIGNAL
    input  logic        csr_bad,             // 它要用的 CSR 不存在或者不能写
    input  logic [31:0] csr_rdata,
    input  logic [31:0] md_result,
    input  logic [31:0] load_data,
    output logic        exc,                 // 它有异常
    output logic [31:0] cause,
    output logic [31:0] tval,
    output logic        mem_req,             // 它要访存，而且地址没有问题
    output mem_wb_t     y,                   // 交给 MEM/WB 寄存器的内容
    // 只为退休记录服务
    input  logic [31:0] dmem_rdata,
    input  logic [31:0] trap_target,
    input  logic        intr,                // 它是中断 handler 的第一条
    input  logic [31:0] intr_cause
);
    logic is_mem, misaligned, ram, device;
    assign is_mem     = x.ctrl.mem_re || x.ctrl.mem_we;
    assign misaligned = (x.funct3[1:0] == 2'b01 && x.result[0]) || (x.funct3[1:0] == 2'b10 && x.result[1:0] != 2'b00);

    pma #(.RAM_BASE (RAM_BASE), .RAM_BYTES (RAM_BYTES)) u_pma (.addr (x.result), .ram, .device);

    // 异常的先后：前面几段带过来的，没有这个 CSR，地址没对齐，这个地址上什么都没有
    always_comb begin
        exc   = x.valid;
        cause = {28'b0, x.sys.cause};
        tval  = x.sys.tval;
        if (!x.sys.exc) begin
            if (x.sys.csr && csr_bad) begin
                cause = 32'd2;
            end else if (is_mem && misaligned) begin
                cause = x.ctrl.mem_we ? 32'd6 : 32'd4;
                tval  = x.result;
            end else if (is_mem && !ram && !device) begin
                cause = x.ctrl.mem_we ? 32'd7 : 32'd5;
                tval  = x.result;
            end else begin
                exc = 1'b0;
            end
        end
    end
    assign mem_req = x.valid && is_mem && !exc;

    logic [3:0]  size;
    logic [31:0] size_bits, wb_data;
    assign size      = (x.funct3[1:0] == 2'b00) ? 4'b0001 : (x.funct3[1:0] == 2'b01) ? 4'b0011 : 4'b1111;
    assign size_bits = {{8{size[3]}}, {8{size[2]}}, {8{size[1]}}, {8{size[0]}}};
    assign wb_data   = x.sys.csr ? csr_rdata : x.muldiv ? md_result : x.ctrl.mem_re ? load_data : x.result;

    always_comb begin
        y           = '0;
        y.valid     = x.valid;
        y.we        = x.valid && x.ctrl.reg_we && x.rd != 5'd0 && !exc;      // 引发异常的指令不写寄存器
        y.halt      = x.ctrl.halt;
        y.rd        = x.rd;
        y.wb_data   = wb_data;
        y.ret       = x.ret;
        y.ret.valid = x.valid;
        y.ret.intr  = intr;
        y.ret.cause = exc ? cause : intr ? intr_cause : 32'd0;
        if (exc) begin
            y.ret.trap    = 1'b1;
            y.ret.next_pc = trap_target;
        end else begin
            if (y.we) begin
                y.ret.rd      = x.rd;
                y.ret.rd_data = wb_data;
            end
            if (is_mem) y.ret.mem_addr = x.result;
            if (x.ctrl.mem_re) begin
                y.ret.mem_rmask = size;
                y.ret.mem_rdata = (dmem_rdata >> {x.result[1:0], 3'b000}) & size_bits;
            end
            if (x.ctrl.mem_we) begin
                y.ret.mem_wmask = size;
                y.ret.mem_wdata = x.store_data & size_bits;
            end
        end
    end
endmodule
