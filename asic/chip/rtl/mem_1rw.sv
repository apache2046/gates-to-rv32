// 和 computer/rtl/mem/mem_1rw.sv 一样的接口，里面换成 IHP 的单口 SRAM 宏：做芯片时用这一个文件顶替那一个。
// 一个周期里要么读、要么写；en 是 0，或者在写，读出口都保持原来的值。宏正好也是这样
module mem_1rw #(
    parameter int DEPTH = 1024
) (
    input  logic                     clk,
    input  logic                     en,
    input  logic [3:0]               we,        // 全 0 是读
    input  logic [$clog2(DEPTH)-1:0] addr,
    input  logic [31:0]              wdata,
    output logic [31:0]              rdata
);
    logic [31:0] mask;
    assign mask = {{8{we[3]}}, {8{we[2]}}, {8{we[1]}}, {8{we[0]}}};
`define SRAM_1P(NAME, A) \
        NAME u ( \
            .A_CLK(clk), .A_MEN(en), .A_WEN(we != 4'd0), .A_REN(we == 4'd0), .A_ADDR(A'(addr)), .A_DIN(wdata), .A_BM(mask), .A_DLY(1'b1), .A_DOUT(rdata), \
            .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0), .A_BIST_WEN(1'b0), .A_BIST_REN(1'b0), .A_BIST_ADDR({A{1'b0}}), .A_BIST_DIN(32'd0), .A_BIST_BM(32'd0));
    case (DEPTH)
        256:     begin : g `SRAM_1P(RM_IHPSG13_1P_256x32_c2_bm_bist, 8) end
        512:     begin : g `SRAM_1P(RM_IHPSG13_1P_512x32_c2_bm_bist, 9) end
        1024:    begin : g `SRAM_1P(RM_IHPSG13_1P_1024x32_c2_bm_bist, 10) end
        2048:    begin : g `SRAM_1P(RM_IHPSG13_1P_2048x32_c2_bm_bist, 11) end
        default: begin : g $error("没有这么深的 32 位单口宏"); end
    endcase
`undef SRAM_1P
endmodule
