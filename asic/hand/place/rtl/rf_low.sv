// 寄存器堆，锁存器版，clk 为低时写：端口和行为与 cpu/common/regfile.sv 的 BYPASS = 1 相同（只看每个周期末尾）。
//   · we、waddr、wdata 直接来自触发器：clk 升起以后变一次，clk 落下之前已经稳住，然后整个低电平期间不动
//   · 写脉冲在 clk 为低的那半个周期出现，锁存器透明，新值一路走到读口：周期末尾读到的就是正在写的值，不用另做旁路
//   ONEHOT = 0  读口写成 words[raddr]，由综合工具选怎样搭；1  写成“选中的那个字和数据相与，再全部相或”
//   AOI = 1     每一位锁存器直接例化成两个互相咬住的 a21oi_1。工具不知道这两个门有保持时间，不会替它垫延迟，所以写数据线上的延迟单元也自己写
//   ORDER = 1   （要 AOI = 1）读口的前两级也直接例化：每一位都照同样的次序，两个字一个 o22ai_1，八个字一个 nor4_1。只写“相与、相或”的话，
//               综合工具给每一位挑一种不同的分组，面积一样，整齐没有了
module rf_low #(
    parameter bit ONEHOT = 1'b1,
    parameter bit AOI    = 1'b0,
    parameter bit ORDER  = 1'b0
) (
    input  logic        clk,
    input  logic        we,
    input  logic [4:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [4:0]  raddr1,
    output logic [31:0] rdata1,
    input  logic [4:0]  raddr2,
    output logic [31:0] rdata2
);
    logic [31:0][31:0] words;
    assign words[0] = 32'd0;                                        // x0 不占存储
    logic [31:0][31:0] words_n;                                     // 存的值的反相，两个门里的另一个本来就有
    assign words_n[0] = '1;
    logic [31:0] d, wdata_n;
    if (AOI) begin : g_late
        for (genvar b = 0; b < 32; b++) begin : g_bit
            sky130_fd_sc_hd__dlygate4sd3_1 u_late (.A (wdata[b]), .X (d[b]));
        end
    end else begin : g_direct
        assign d = wdata;
    end
    assign wdata_n = ~d;

    for (genvar i = 1; i < 32; i++) begin : g_word
        logic        off, g;
        logic [31:0] q;
        assign off = !(we && waddr == 5'(i));
        // 直接例化库里的门：和时钟有关的这一级不许综合工具改动，否则可能长出毛刺
        sky130_fd_sc_hd__nor2_4 u_g (.A (clk), .B (off), .Y (g));
        if (AOI) begin : g_aoi
            logic [31:0] n;
            for (genvar b = 0; b < 32; b++) begin : g_bit
                sky130_fd_sc_hd__a21oi_1 u_n (.A1 (d[b]),       .A2 (g), .B1 (q[b]), .Y (n[b]));
                sky130_fd_sc_hd__a21oi_1 u_q (.A1 (wdata_n[b]), .A2 (g), .B1 (n[b]), .Y (q[b]));
            end
        end else begin : g_dlx
            always_latch
                if (g) q = d;
        end
        assign words[i] = q;
        if (AOI) begin : g_inv
            assign words_n[i] = g_aoi.n;
        end else begin : g_no_inv
            assign words_n[i] = '1;                                 // 没有人用
        end
    end

    if (ORDER) begin : g_order
        for (genvar p = 0; p < 2; p++) begin : g_port
            logic [4:0]  ra;
            logic [31:0] off;                                       // 选择线，低有效
            logic [31:0] data;
            assign ra = (p == 0) ? raddr1 : raddr2;
            always_comb
                for (int i = 0; i < 32; i++) off[i] = !(ra == 5'(i));
            for (genvar b = 0; b < 32; b++) begin : g_bit
                logic [15:0] two;                                   // 两个字里选中的那个存 1，它就是 1
                logic [3:0]  eight_n;
                for (genvar k = 0; k < 16; k++) begin : g_two
                    if (k == 0) begin : g_x1
                        sky130_fd_sc_hd__nor2_1 u_r1 (.A (off[1]), .B (words_n[1][b]), .Y (two[0]));
                    end else begin : g_xx
                        sky130_fd_sc_hd__o22ai_1 u_r1 (.Y (two[k]),
                            .A1 (off[2 * k]),     .A2 (words_n[2 * k][b]),
                            .B1 (off[2 * k + 1]), .B2 (words_n[2 * k + 1][b]));
                    end
                end
                for (genvar h = 0; h < 4; h++) begin : g_eight
                    sky130_fd_sc_hd__nor4_1 u_r2 (.Y (eight_n[h]),
                        .A (two[4 * h]), .B (two[4 * h + 1]), .C (two[4 * h + 2]), .D (two[4 * h + 3]));
                end
                assign data[b] = !(&eight_n);
            end
        end
        assign rdata1 = g_port[0].data;
        assign rdata2 = g_port[1].data;
    end else if (ONEHOT) begin : g_onehot
        always_comb begin
            rdata1 = 32'd0;
            rdata2 = 32'd0;
            for (int i = 1; i < 32; i++) begin
                rdata1 |= words[i] & {32{raddr1 == 5'(i)}};
                rdata2 |= words[i] & {32{raddr2 == 5'(i)}};
            end
        end
    end else begin : g_index
        assign rdata1 = words[raddr1];
        assign rdata2 = words[raddr2];
    end
endmodule
