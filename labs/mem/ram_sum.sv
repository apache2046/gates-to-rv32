// 从块 RAM 里取数，再累加：用来量“RAM 的输出要不要再寄存一级”。
// OUTREG = 0：RAM 的输出直接进 32 位加法器；OUTREG = 1：中间多一级寄存器，结果晚一个周期
module ram_sum #(
    parameter bit OUTREG = 1'b0
) (
    input  logic        clk,
    input  logic        rst,
    input  logic        we,
    input  logic [8:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [8:0]  raddr,
    output logic [31:0] sum
);
    (* no_rw_check *) logic [31:0] mem [512];
    logic [31:0] q, d;

    always_ff @(posedge clk) begin
        if (we) mem[waddr] <= wdata;
    end
    always_ff @(posedge clk) q <= mem[raddr];           // 块 RAM 自带的那一级

    if (OUTREG) begin : g_reg
        always_ff @(posedge clk) d <= q;                // 用普通触发器再接一级
    end else begin : g_direct
        assign d = q;
    end

    always_ff @(posedge clk) begin
        if (rst) sum <= '0;
        else     sum <= sum + d;
    end
endmodule
