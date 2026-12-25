// 练习 sdpram：一个写口、一个读口的双口 RAM
//   1. we = 1：在时钟沿把 wdata 写进 waddr。
//   2. re = 1：在时钟沿读 raddr，数据在这个沿之后出现在 rdata 上（同步读）。
//      re = 0 的周期，rdata 保持不变。
//   3. 同一个沿上写和读的是同一个单元时，读到的是新写的数据（写优先）。
//   4. 综合到 iCE40，存储要落进 1 块块 RAM，触发器不超过 24 个：
//      存储本身不许用触发器搭，也别让综合器替你补一堆保护电路。
//   内容不用复位，第一次写之前读到什么不作要求。
module sdpram #(
    parameter int W = 8,
    parameter int D = 256
) (
    input  logic                 clk,
    input  logic                 we,
    input  logic [$clog2(D)-1:0] waddr,
    input  logic [W-1:0]         wdata,
    input  logic                 re,
    input  logic [$clog2(D)-1:0] raddr,
    output logic [W-1:0]         rdata
);
    logic [W-1:0] mem [D];

    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
    end

    // 下面这一行是异步读：地址一变，数据马上跟着变。换掉它
    assign rdata = mem[raddr];

    logic unused;
    assign unused = re;
endmodule
