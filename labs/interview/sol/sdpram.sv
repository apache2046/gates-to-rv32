// sdpram 的参考答案：块 RAM 老老实实地读，撞上的时候用旁边记下来的新数据顶替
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
    logic [W-1:0] ram_q;                 // 块 RAM 自己的读出寄存器
    logic [W-1:0] new_q;                 // 撞上时要用的新数据
    logic         hit, hit_q;            // 这次读撞上了写；以及它晚一个周期的样子

    assign hit = we && (waddr == raddr);

    // 撞上时块 RAM 读到什么都行，反正不用它。写 'x 就是把这句话告诉综合器，它就不必加保护电路
    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
        if (re) ram_q <= hit ? 'x : mem[raddr];
    end

    always_ff @(posedge clk) begin
        if (re) begin                    // 和 ram_q 同进退：re = 0 时三个寄存器都不动
            hit_q <= hit;
            new_q <= wdata;
        end
    end

    assign rdata = hit_q ? new_q : ram_q;
endmodule
