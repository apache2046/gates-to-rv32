// 只在量 core_sys 的时钟周期时顶替 cpu/sys/rtl/ram.sv：接口相同，里面换成一个假想的 SRAM 宏单元。
// 综合工具不打开它；时序工具按 hw.py 写的那份说明书算：时钟沿之后多少纳秒，读出来的数才到。
module ram #(
    parameter int DEPTH = 512,
    parameter int WIDTH = 32,
    parameter int LANE  = WIDTH
) (
    input  logic                     clk,
    input  logic [$clog2(DEPTH)-1:0] raddr,
    output logic [WIDTH-1:0]         rdata,
    input  logic [WIDTH/LANE-1:0]    we,
    input  logic [$clog2(DEPTH)-1:0] waddr,
    input  logic [WIDTH-1:0]         wdata
);
    logic [63:0] q;
    RAMSYNC u_macro (.CK (clk), .RA (16'(raddr)), .WA (16'(waddr)), .WE (8'(we)), .D (64'(wdata)), .Q (q));
    assign rdata = q[WIDTH-1:0];
endmodule

(* blackbox *)
module RAMSYNC (
    input  logic        CK,
    input  logic [15:0] RA,
    input  logic [15:0] WA,
    input  logic [7:0]  WE,
    input  logic [63:0] D,
    output logic [63:0] Q
);
endmodule
