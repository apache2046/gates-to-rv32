// 检查：order
// 故意弄错：读口第一级，每一对里的第二个字接成了第一个字的选择线
// 寄存器堆写成 RTL，可是把次序留住：每一位都照同一条公式接，工具综合的时候打乱不了。
// 端口和 cpu/common/regfile.sv 一样，写法和 asic/hand/place 那份网表一样：clk 为低的半拍写，同一个周期就读得到新值。
//
//   点名的：一位存储（两个咬住的 a21oi_1）、写脉冲、读口的前两级。它们有 32 份或 992 份，次序全靠它们
//   不点名：译码、读口的最后一级，综合工具自己选
//
// 只写“选中的字和数据相与，再全部相或”的话，综合工具给每一位挑一种不同的分组，32 位有 32 种接法；面积一样，摆放的时候就全搅在一起了。
module regfile #(
    parameter bit BYPASS = 1'b1                         // 只为了和原来的端口一致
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
    logic [31:0] wdata_n;
    logic [31:0] words_n [32];                          // 存的值的反相：读口接这一头
    logic [7:0]  grp;                                   // 四个字一组的写脉冲
    assign wdata_n    = ~wdata;
    assign words_n[0] = '1;                             // x0 不占存储

    for (genvar h = 0; h < 8; h++) begin : g_grp
        sky130_fd_sc_hd__nor2_1 u_g (.A (clk), .B (!(we && waddr[4:2] == 3'(h))), .Y (grp[h]));
    end

    for (genvar w = 1; w < 32; w++) begin : g_word
        logic        g;                                 // 只有时钟能让它动：地址和使能在 clk 变低以前早已稳住
        logic [31:0] q, n;
        sky130_fd_sc_hd__and2_4 u_g (.A (grp[w / 4]), .B (waddr[1:0] == 2'(w)), .X (g));
        for (genvar b = 0; b < 32; b++) begin : g_bit
            sky130_fd_sc_hd__a21oi_1 u_n (.A1 (wdata[b]),   .A2 (g), .B1 (q[b]), .Y (n[b]));
            sky130_fd_sc_hd__a21oi_1 u_q (.A1 (wdata_n[b]), .A2 (g), .B1 (n[b]), .Y (q[b]));
        end
        assign words_n[w] = n;
    end

    for (genvar p = 0; p < 2; p++) begin : g_port
        logic [4:0]  ra;
        logic [31:0] off, data;                         // off：选择线，低有效
        assign ra = (p == 0) ? raddr1 : raddr2;
        for (genvar w = 0; w < 32; w++) begin : g_off
            assign off[w] = !(ra == 5'(w));
        end
        for (genvar b = 0; b < 32; b++) begin : g_bit
            logic [15:0] two;                           // 两个字里选中的那个存 1，它就是 1
            logic [3:0]  eight_n;
            for (genvar k = 0; k < 16; k++) begin : g_two
                if (k == 0) begin : g_x1
                    sky130_fd_sc_hd__nor2_1 u_r1 (.A (off[1]), .B (words_n[1][b]), .Y (two[0]));
                end else begin : g_xx
                    sky130_fd_sc_hd__o22ai_1 u_r1 (.A1 (off[2 * k]), .A2 (words_n[2 * k][b]), .B1 (off[2 * k]), .B2 (words_n[2 * k + 1][b]), .Y (two[k]));
                end
            end
            for (genvar h = 0; h < 4; h++) begin : g_eight
                sky130_fd_sc_hd__nor4_1 u_r2 (.A (two[4 * h]), .B (two[4 * h + 1]), .C (two[4 * h + 2]), .D (two[4 * h + 3]), .Y (eight_n[h]));
            end
            assign data[b] = !(&eight_n);
        end
    end
    assign rdata1 = g_port[0].data;
    assign rdata2 = g_port[1].data;
endmodule
