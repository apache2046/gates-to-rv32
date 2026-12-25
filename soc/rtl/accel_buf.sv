// 阵列前面的缓冲：N 条 RAM 并排，一条放矩阵的一行。
//   写：一个周期一个字，写进某一条。读：N 条同时读同一个位置，一个周期就得到一整列，每行一个字节。
//   内存里的数是一行接一行放的，阵列要的是一列一列的；转这个弯的就是它。
//   给出地址以后，过两个周期数据才出来：RAM 读一个周期，挑出字节再存一个周期。
//   少了后面那个寄存器，RAM、选择器、乘法器、加法器就全挤在一个周期里，时钟快不起来。
module accel_buf #(
    parameter int N     = 8,
    parameter int DEPTH = 512                      // 每条 RAM 有几个字
) (
    input  logic                     clk,
    input  logic                     we,
    input  logic [$clog2(N)-1:0]     bank,         // 写哪一条
    input  logic [$clog2(DEPTH)-1:0] waddr,
    input  logic [31:0]              wdata,
    input  logic [$clog2(DEPTH)-1:0] raddr,        // 读第几个字
    input  logic [1:0]               rbyte,        // 要这个字里的第几个字节
    output logic [8*N-1:0]           q
);
    logic [1:0] sel;                               // 数据晚一个周期，挑字节的信号也要晚一个周期
    always_ff @(posedge clk) sel <= rbyte;

    for (genvar r = 0; r < N; r++) begin : g_bank
        logic [31:0] mem [0:DEPTH-1];
        logic [31:0] word;
        always_ff @(posedge clk) begin
            if (we && bank == $clog2(N)'(r)) mem[waddr] <= wdata;
            word          <= mem[raddr];
            q[8*r +: 8]   <= word[8*sel +: 8];
        end
    end
endmodule
