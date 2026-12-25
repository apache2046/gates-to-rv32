// 会自己清零的块 RAM：复位之后用 DEPTH 个周期逐个单元写 0。
// 清零期间 busy = 1，外面的读写不算数，要等 busy 落下再来。
module ram_clr #(
    parameter  int WIDTH = 32,
    parameter  int DEPTH = 256,
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    output logic             busy,
    input  logic             we,
    input  logic [AW-1:0]    addr,
    input  logic [WIDTH-1:0] wdata,
    output logic [WIDTH-1:0] rdata
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW-1:0]    cnt;                       // 正在清哪一个单元

    always_ff @(posedge clk) begin
        if (rst) begin
            busy <= 1'b1;
            cnt  <= '0;
        end else if (busy) begin
            cnt <= cnt + 1'b1;
            if (cnt == AW'(DEPTH - 1)) busy <= 1'b0;
        end
    end

    // 写口前面加选择器：清零期间归计数器用，平时归外面用
    logic             wr;
    logic [AW-1:0]    a;
    logic [WIDTH-1:0] d;
    assign wr = busy || we;
    assign a  = busy ? cnt : addr;
    assign d  = busy ? '0  : wdata;

    always_ff @(posedge clk) begin
        if (wr) mem[a] <= d;
        else    rdata  <= mem[a];
    end
endmodule
