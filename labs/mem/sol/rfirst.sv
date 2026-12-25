// 参考答案：把写优先改成读优先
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
    logic             we_q;
    logic [AW-1:0]    waddr_q;
    logic [WIDTH-1:0] wdata_q;

    // 写整个推迟一个周期再交给硬宏
    always_ff @(posedge clk) begin
        we_q    <= we && !rst;
        waddr_q <= waddr;
        wdata_q <= wdata;
    end

    // 撞地址的那个沿，写还没有到硬宏，读到的自然是旧值；
    // 下一个沿写到了，这时去读同一个单元，靠硬宏自己的写优先拿到新值
    macro_wf #(.WIDTH(WIDTH), .DEPTH(DEPTH)) u_ram (
        .clk(clk), .we(we_q), .waddr(waddr_q), .wdata(wdata_q), .raddr(raddr), .rdata(rdata)
    );
endmodule
