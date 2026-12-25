// 比较两份处理器时用的外壳：只留下从外面看得见的东西，没有人看的值统统变成 0。
// 不访存的时候地址是多少，不写的字节是什么，没有指令退休时记录里写着什么，都不算差别。
// 复位期间不比，所以 rst 固定成 0
module seen (
    input  logic        clk,
    input  logic [31:0] insn, rdata,
    output logic [31:0] pc, addr, wdata,
    output logic [3:0]  wstrb,
    output logic        re, halt, illegal,
    output rv_pkg::retire_t ret
);
    logic [31:0]     a, d;
    rv_pkg::retire_t r;

    core_mut u (
        .clk, .rst (1'b0), .imem_addr (pc), .imem_rdata (insn),
        .dmem_addr (a), .dmem_re (re), .dmem_wdata (d), .dmem_wstrb (wstrb), .dmem_rdata (rdata),
        .halt, .illegal, .ret (r)
    );
    assign addr  = (re || wstrb != 4'b0000) ? a : 32'd0;
    assign wdata = d & {{8{wstrb[3]}}, {8{wstrb[2]}}, {8{wstrb[1]}}, {8{wstrb[0]}}};
    assign ret   = r.valid ? r : '0;
endmodule
