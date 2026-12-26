// 和 cpu/sys/rtl/ram.sv 一样的接口，里面换成 IHP 的 SRAM 宏：做芯片时用这一个文件顶替那一个。
// 要的是一个写口、一个读口，而且同一个周期两样都能做，所以用双口宏：A 口只写，B 口只读。
// 现成的宏只有固定的几种大小，怎么凑：
//   · 很小的（MRU 那一位）用触发器，比最小的宏还省；
//   · 又窄又深的（预测器的 1024 × 2）把相邻的几个并成一行 8 位，写的时候只写其中一格；
//   · 宽的切成 32 位一片，并排放几个；深度不够一整档的，剩下的空着。
module ram #(
    parameter int DEPTH = 512,                  // 2 的幂
    parameter int WIDTH = 32,
    parameter int LANE  = WIDTH                 // 一个写使能管几位；按字节写就是 8
) (
    input  logic                     clk,
    input  logic [$clog2(DEPTH)-1:0] raddr,
    output logic [WIDTH-1:0]         rdata,
    input  logic [WIDTH/LANE-1:0]    we,
    input  logic [$clog2(DEPTH)-1:0] waddr,
    input  logic [WIDTH-1:0]         wdata
);
    localparam int AW   = $clog2(DEPTH);
    localparam int KIND = DEPTH * WIDTH <= 512 ? 0 : WIDTH <= 4 ? 1 : 2;

    logic [WIDTH-1:0] mask;                     // 宏按位写：哪几位要写
    always_comb
        for (int i = 0; i < WIDTH; i++) mask[i] = we[i / LANE];

    case (KIND)
        0: begin : g_ff
            logic [WIDTH-1:0] mem [DEPTH];
            always_ff @(posedge clk) begin
                for (int i = 0; i < WIDTH; i++)
                    if (mask[i]) mem[waddr][i] <= wdata[i];
                rdata <= mem[raddr];
            end
        end
        1: begin : g_fold
            localparam int N  = WIDTH == 1 ? 8 : WIDTH == 2 ? 4 : 2;       // 几个并成一行
            localparam int NW = $clog2(N);
            logic [NW-1:0]      sel;
            logic [N*WIDTH-1:0] q;
            always_ff @(posedge clk) sel <= raddr[NW-1:0];
            assign rdata = q[sel*WIDTH +: WIDTH];
            sram #(.DEPTH(DEPTH / N), .WIDTH(N * WIDTH)) u_mem (
                .clk, .we(|we), .raddr(raddr[AW-1:NW]), .rdata(q),
                .waddr(waddr[AW-1:NW]), .wdata({N{wdata}}), .mask((N*WIDTH)'(mask) << (waddr[NW-1:0] * WIDTH))
            );
        end
        default: begin : g_sram
            for (genvar k = 0; 32 * k < WIDTH; k++) begin : g_col
                localparam int W = (WIDTH - 32 * k < 32) ? WIDTH - 32 * k : 32;
                sram #(.DEPTH(DEPTH), .WIDTH(W), .WHOLE(LANE >= WIDTH)) u_mem (
                    .clk, .we(|we), .raddr, .rdata(rdata[32*k +: W]),
                    .waddr, .wdata(wdata[32*k +: W]), .mask(mask[32*k +: W])
                );
            end
        end
    endcase
endmodule

// 挑一个放得下的宏。宏自带一套测试用的口（BIST），这里不用，全接 0；DLY 按说明书一定要接 1
/* verilator lint_off DECLFILENAME */
module sram #(
    parameter int DEPTH = 512,
    parameter int WIDTH = 32,
    parameter bit WHOLE = 1'b0                  // 1：每次都整行一起写，不需要按位的写使能
) (
    input  logic                     clk, we,
    input  logic [$clog2(DEPTH)-1:0] raddr, waddr,
    output logic [WIDTH-1:0]         rdata,
    input  logic [WIDTH-1:0]         wdata, mask
);
`define SRAM_2P(NAME, A, W) \
        logic [W-1:0] q, unused_q; \
        NAME u ( \
            .A_CLK(clk), .A_MEN(we),   .A_WEN(we),   .A_REN(1'b0), .A_ADDR(A'(waddr)), .A_DIN(W'(wdata)), .A_BM(W'(mask)), .A_DLY(1'b1), .A_DOUT(unused_q), \
            .B_CLK(clk), .B_MEN(1'b1), .B_WEN(1'b0), .B_REN(1'b1), .B_ADDR(A'(raddr)), .B_DIN({W{1'b0}}), .B_BM({W{1'b0}}), .B_DLY(1'b1), .B_DOUT(q), \
            .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0), .A_BIST_WEN(1'b0), .A_BIST_REN(1'b0), .A_BIST_ADDR({A{1'b0}}), .A_BIST_DIN({W{1'b0}}), .A_BIST_BM({W{1'b0}}), \
            .B_BIST_CLK(1'b0), .B_BIST_EN(1'b0), .B_BIST_MEN(1'b0), .B_BIST_WEN(1'b0), .B_BIST_REN(1'b0), .B_BIST_ADDR({A{1'b0}}), .B_BIST_DIN({W{1'b0}}), .B_BIST_BM({W{1'b0}})); \
        assign rdata = q[WIDTH-1:0]; \
        logic unused; \
        assign unused = &{1'b0, unused_q, q};

    // 用 case 而不是一串 else if：Yosys 会给每个 else if 多套一层名字，布图规划里就要写成 genblk1.genblk1.…
    localparam int D    = DEPTH <= 256 ? 0 : DEPTH <= 512 ? 10 : DEPTH <= 1024 ? 20 : 30;
    localparam int KIND = DEPTH > 64 ? D + (WIDTH <= 8 ? 0 : WIDTH <= 16 ? 1 : 2) : WIDTH <= 22 ? 40 : WHOLE ? 41 : 2;
    case (KIND)
        0:       begin : g `SRAM_2P(RM_IHPSG13_2P_256x8_c2_bm_bist, 8, 8) end
        1:       begin : g `SRAM_2P(RM_IHPSG13_2P_256x16_c2_bm_bist, 8, 16) end
        2:       begin : g `SRAM_2P(RM_IHPSG13_2P_256x32_c2_bm_bist, 8, 32) end
        10:      begin : g `SRAM_2P(RM_IHPSG13_2P_512x8_c2_bm_bist, 9, 8) end
        11:      begin : g `SRAM_2P(RM_IHPSG13_2P_512x16_c2_bm_bist, 9, 16) end
        12:      begin : g `SRAM_2P(RM_IHPSG13_2P_512x32_c2_bm_bist, 9, 32) end
        20, 21:  begin : g `SRAM_2P(RM_IHPSG13_2P_1024x16_c2_bm_bist, 10, 16) end
        22:      begin : g `SRAM_2P(RM_IHPSG13_2P_1024x32_c2_bm_bist, 10, 32) end
        40:      begin : g `SRAM_2P(RM_IHPSG13_2P_64x22_c2_bm_bist, 6, 22) end
        41:      begin : g                      // 64 行里最宽的这一种，既没有按位写，也没有测试口
            logic [31:0] q, unused_q;
            RM_IHPSG13_2P_64x32_c2 u (
                .A_CLK (clk), .A_MEN (we),   .A_WEN (we),   .A_REN (1'b0), .A_ADDR (6'(waddr)), .A_DIN (32'(wdata)), .A_DLY (1'b1), .A_DOUT (unused_q),
                .B_CLK (clk), .B_MEN (1'b1), .B_WEN (1'b0), .B_REN (1'b1), .B_ADDR (6'(raddr)), .B_DIN (32'd0),      .B_DLY (1'b1), .B_DOUT (q));
            assign rdata = q[WIDTH-1:0];
            logic unused;
            assign unused = &{1'b0, unused_q, q, mask};
        end
        default: begin : g $error("没有这么深的双口宏"); end
    endcase
`undef SRAM_2P
endmodule
