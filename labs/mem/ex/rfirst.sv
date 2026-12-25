// 练习：把写优先改成读优先。
// 手上只有一种 RAM 硬宏 macro_wf，读写撞在同一个单元时它给新值；你的设计需要的是旧值。
// 不许改 macro_wf，也不许自己再放一个数组，只在它外面加东西，让整个模块从外面看是读优先：
//   · 同一个沿上写单元 A、读单元 A：读到写之前的旧值
//   · 下一个沿再读 A：必须已经是新值
module rfirst #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 16,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             we,
    input  logic [AW-1:0]    waddr,
    input  logic [WIDTH-1:0] wdata,
    input  logic [AW-1:0]    raddr,
    output logic [WIDTH-1:0] rdata
);
    // 现在是直接接上去的，所以撞地址时给出新值
    macro_wf #(.WIDTH(WIDTH), .DEPTH(DEPTH)) u_ram (
        .clk(clk), .we(we && !rst), .waddr(waddr), .wdata(wdata), .raddr(raddr), .rdata(rdata)
    );
endmodule
