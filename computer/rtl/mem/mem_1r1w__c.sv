// 变体 C 用这一份顶替 mem_1r1w.sv：IHP 的双口宏最深 1024 行，所以把相邻的两格并成 32 位的一行，写的时候只写其中一半。
// 里面还是 cpu/sys/rtl/ram.sv 的那个 ram，和 cache 用的是同一种，做版图时一起换成宏。
module mem_1r1w #(
    parameter int DEPTH = 2048,
    parameter int WIDTH = 16
) (
    input  logic                     clk,
    input  logic                     we,
    input  logic [$clog2(DEPTH)-1:0] waddr,
    input  logic [WIDTH-1:0]         wdata,
    input  logic [$clog2(DEPTH)-1:0] raddr,
    output logic [WIDTH-1:0]         rdata
);
    logic [2*WIDTH-1:0] pair;
    logic               odd;                 // 读的是一行里的哪一半
    always_ff @(posedge clk) odd <= raddr[0];
    assign rdata = odd ? pair[WIDTH +: WIDTH] : pair[0 +: WIDTH];
    ram #(.DEPTH(DEPTH / 2), .WIDTH(2 * WIDTH), .LANE(WIDTH)) u_ram (
        .clk, .raddr(raddr[$clog2(DEPTH)-1:1]), .rdata(pair),
        .we({we && waddr[0], we && !waddr[0]}), .waddr(waddr[$clog2(DEPTH)-1:1]), .wdata({2{wdata}})
    );
endmodule
