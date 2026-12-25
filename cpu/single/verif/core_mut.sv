// 带错误开关的处理器。里面的 core_single 是一份网表，埋着几百处错误
// （由 verif/mutants.py 用 Yosys 的 mutate 命令埋进去）。mutsel 等于几，第几处就生效；
// 0 是一处都不生效，和原来的处理器相同
module core_mut #(
    parameter logic [31:0] RESET_PC = 32'h0000_0000      // 网表里已经固定成 0
) (
    input  logic        clk,
    input  logic        rst,
    output logic [31:0] imem_addr,
    input  logic [31:0] imem_rdata,
    output logic [31:0] dmem_addr,
    output logic        dmem_re,
    output logic [31:0] dmem_wdata,
    output logic [3:0]  dmem_wstrb,
    input  logic [31:0] dmem_rdata,
    output logic        halt,
    output logic        illegal,
    output rv_pkg::retire_t ret
);
    logic [9:0] mutsel;
`ifdef MUTSEL
    assign mutsel = `MUTSEL;                             // 形式验证：编译的时候就选定
`else
    int unsigned pick;                                   // 仿真：运行的时候用 +mut=N 选
    initial if (!$value$plusargs("mut=%d", pick)) pick = 0;
    assign mutsel = pick[9:0];
`endif

    core_single u (
        .clk, .rst, .imem_addr, .imem_rdata, .dmem_addr, .dmem_re, .dmem_wdata, .dmem_wstrb, .dmem_rdata,
        .halt, .illegal, .ret, .mutsel
    );
endmodule
