// 一组带写使能的寄存器，和寄存器堆的写口一样：N 个 W 位的字，每个周期最多写一个。
// GATE = 0  使能写在 if 里，时钟每个周期都送到每一只触发器
// GATE = 1  手工例化时钟门控单元：不写的字，时钟沿根本送不到
// 两种写法的功能完全一样。综合时给 GATE = 0 加上 --icg，工具会自己改成 GATE = 1 的样子。
module bank #(
    parameter  int N    = 8,
    parameter  int W    = 32,
    parameter  int GATE = 0,
    localparam int AW   = $clog2(N)
) (
    input  logic          clk,
    input  logic          we,
    input  logic [AW-1:0] waddr, raddr,
    input  logic [W-1:0]  wdata,
    output logic [W-1:0]  rdata
);
    logic [W-1:0] q [N];
    logic [N-1:0] hit;

    always_comb begin
        hit = '0;
        hit[waddr] = we;
    end

    for (genvar i = 0; i < N; i++) begin : g_word
        if (GATE == 1) begin : g_icg
            logic gclk;
            icg u_icg (.clk, .en (hit[i]), .gclk);
            always_ff @(posedge gclk) q[i] <= wdata;
        end else begin : g_mux
            always_ff @(posedge clk) if (hit[i]) q[i] <= wdata;
        end
    end
    assign rdata = q[raddr];
endmodule
