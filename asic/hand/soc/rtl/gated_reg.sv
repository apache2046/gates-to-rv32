// 一组共用使能的寄存器。en 为 0 时时钟沿根本不来，所以每一位前面不用放“保持原值”的二选一。
// 每 CHUNK 位配一个时钟门控单元：它一个人推得动这么多触发器，正好当时钟树最末一级的缓冲器用。
//
// 形式验证的工具只认一个时钟，编译时加 -DNO_GATE，换成功能相同、不门控的写法。
module gated_reg #(
    parameter int W     = 32,
    parameter int CHUNK = 32
) (
    input  logic         clk,
    input  logic         en,
    input  logic [W-1:0] d,
    output logic [W-1:0] q
);
`ifdef NO_GATE
    always_ff @(posedge clk) if (en) q <= d;
`else
    for (genvar k = 0; k * CHUNK < W; k++) begin : g_chunk
        localparam int HI = ((k + 1) * CHUNK < W) ? (k + 1) * CHUNK - 1 : W - 1;
        logic                  gclk;
        logic [HI-k*CHUNK : 0] r;                       // 每一块有自己的名字，网表和 RTL 才好一一配对
        icg u_icg (.clk (clk), .en (en), .gclk (gclk));
        always_ff @(posedge gclk) r <= d[HI : k*CHUNK];
        assign q[HI : k*CHUNK] = r;
    end
`endif
endmodule
