// 练习：延迟几个周期可以随时调的延迟线。dout 应当等于 n 个周期之前的 din，和 n 级触发器串起来一样。
//   · 2 ≤ n ≤ DEPTH，运行中 n 不变
//   · 里面用一块 RAM：din 每个周期都写进 wp 指的单元，wp 一直往前转圈
//   · 读是同步的，读地址由 wp 和 n 算出来
module delay #(
    parameter  int WIDTH = 8,
    parameter  int DEPTH = 64,                  // 必须是 2 的幂，指针才能自然绕回
    localparam int AW    = $clog2(DEPTH)
) (
    input  logic             clk,
    input  logic             rst,
    input  logic [AW:0]      n,
    input  logic [WIDTH-1:0] din,
    output logic [WIDTH-1:0] dout
);
    logic [WIDTH-1:0] mem [DEPTH];
    logic [AW-1:0]    wp, rp;

    always_ff @(posedge clk) begin
        if (rst) wp <= '0;
        else     wp <= wp + 1'b1;
    end

    assign rp = wp - n[AW-1:0];                 // 要改：差了几格？先画图数一数

    always_ff @(posedge clk) begin
        mem[wp] <= din;
        dout    <= mem[rp];
    end

    logic unused;
    assign unused = n[AW];                      // n = DEPTH 时低位全 0，减法照样对，最高位用不上
endmodule
