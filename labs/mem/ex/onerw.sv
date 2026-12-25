// 练习：用单口 RAM 搭一读一写。
// 外面有一个读口、一个写口，可能在同一个周期都来；里面只有一块 ram_1p，每个周期只能干一件事。
//   · 读口永远优先：re = 1 的那个沿一定读，沿之后 rdata 给出数据
//   · 写口用 wready 告诉外面能不能收：we 和 wready 同时为 1 的那个沿，这笔写就算收下了
//   · 收下的写如果当时轮不到 RAM，先放进一格缓冲，等哪个周期没有读再写进去
//   · 读到的必须是最新的：读的单元还在缓冲里没写进去，就要把缓冲里的数给出去；
//     和读在同一个沿收下的写不算“之前”，读到的是旧值
//   · 缓冲空着，或者这个周期就能腾空，wready 应当为 1
module onerw #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 64,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             re,
    input  logic [AW-1:0]    raddr,
    output logic [WIDTH-1:0] rdata,
    input  logic             we,
    output logic             wready,
    input  logic [AW-1:0]    waddr,
    input  logic [WIDTH-1:0] wdata
);
    // 现在的写法没有缓冲：有读的周期就不收写，写口被挡得太多。
    // 要加：一格缓冲（有效位、地址、数据）、什么时候装进来、什么时候写出去、读的时候要不要用它
    assign wready = !re && !rst;

    ram_1p #(.WIDTH(WIDTH), .DEPTH(DEPTH)) u_ram (
        .clk(clk), .en(re || (we && wready)), .we(!re),
        .addr(re ? raddr : waddr), .wdata(wdata), .rdata(rdata)
    );
endmodule
