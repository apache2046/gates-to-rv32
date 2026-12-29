// 寄存器堆换成 asic/hand/place 一个单元一个单元搭的那一份：端口和 cpu/common/regfile.sv 一样，综合时是个黑盒子，
// 综合完再把它的网表接进来（nets.py）。它在 clk 为低的半拍写，读口在同一个周期就看得见新值，等于 BYPASS = 1。
module regfile #(
    parameter bit BYPASS = 1'b1
) (
    input  logic        clk,
    input  logic        we,
    input  logic [4:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [4:0]  raddr1,
    output logic [31:0] rdata1,
    input  logic [4:0]  raddr2,
    output logic [31:0] rdata2
);
    rf_hand rf (.clk, .we, .waddr, .wdata, .raddr1, .rdata1, .raddr2, .rdata2);
endmodule

(* blackbox *)
module rf_hand (
    input  logic        clk,
    input  logic        we,
    input  logic [4:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [4:0]  raddr1,
    output logic [31:0] rdata1,
    input  logic [4:0]  raddr2,
    output logic [31:0] rdata2
);
endmodule
