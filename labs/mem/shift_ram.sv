// 和 shift_ff 从外面看一模一样，里面是一块 RAM：数据写进去就不动了，只有指针在转圈。
// RAM 的输出寄存器本身算一级，所以环里只要 N − 1 个单元。
module shift_ram #(
    parameter  int WIDTH = 8,
    parameter  int N     = 256,                  // 不小于 3
    localparam int AW    = $clog2(N - 1)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic             en,
    input  logic [WIDTH-1:0] din,
    output logic [WIDTH-1:0] dout
);
    logic [WIDTH-1:0] mem [N-1];
    logic [AW-1:0]    p;

    always_ff @(posedge clk) begin
        if (rst)     p <= '0;
        else if (en) p <= (p == AW'(N - 2)) ? '0 : p + 1'b1;
    end

    // 同一个沿上：先把最老的那个数取走，再把新的数放进它空出来的位置（读优先）
    always_ff @(posedge clk) begin
        if (en) begin
            dout   <= mem[p];
            mem[p] <= din;
        end
    end
endmodule
