// 参考答案：用单口 RAM 搭一读一写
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
    // 一格缓冲：收下了、还没写进 RAM 的那一笔
    logic             buf_v;
    logic [AW-1:0]    buf_a;
    logic [WIDTH-1:0] buf_d;
    logic             drain;                     // 这个周期把缓冲写进 RAM

    assign drain  = buf_v && !re;
    assign wready = !rst && (!buf_v || drain);   // 空着，或者这个周期就腾空

    always_ff @(posedge clk) begin
        if (rst) begin
            buf_v <= 1'b0;
        end else if (we && wready) begin
            buf_v <= 1'b1;
            buf_a <= waddr;
            buf_d <= wdata;
        end else if (drain) begin
            buf_v <= 1'b0;
        end
    end

    // RAM 这个周期归谁：有读就给读，没有读就写缓冲
    logic [WIDTH-1:0] ram_q;
    ram_1p #(.WIDTH(WIDTH), .DEPTH(DEPTH)) u_ram (
        .clk(clk), .en(re || drain), .we(!re),
        .addr(re ? raddr : buf_a), .wdata(buf_d), .rdata(ram_q)
    );

    // 读的单元正好在缓冲里：把“命中”和数据各记一个周期，和 RAM 的输出对齐
    logic             hit_q;
    logic [WIDTH-1:0] hit_d;
    always_ff @(posedge clk) begin
        if (re) begin
            hit_q <= buf_v && buf_a == raddr;
            hit_d <= buf_d;
        end
    end
    assign rdata = hit_q ? hit_d : ram_q;
endmodule
