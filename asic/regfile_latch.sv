// 锁存器版的寄存器堆：和 cpu/rtl/regfile.sv 一样是 32 个 32 位寄存器、两个读口、一个写口、x0 恒为 0，
// 只是每一位用一个锁存器存，而不是一个触发器。面积小得多，代价是写的时序要仔细安排：
//
//   第 N 拍  给出 we、waddr、wdata
//            · 每个字前面的时钟门控单元在 clk 为低的后半拍锁住“这一拍写不写我”
//   第 N+1 拍 wdata 在上升沿被打进 wdata_q；被选中的那个字的门控时钟 gclk 在这一拍的前半拍为高，
//            那个字的 32 个锁存器透明，存进 wdata_q；后半拍 gclk 回到低，锁存器关上
//
// 所以写进去要晚半拍，同一拍写、下一拍马上读，读到的还是旧值。这里只用来比面积（第 18 章），
// 没有接进处理器。CPU 要用它，得配合流水线把这半拍的时间差安排好。
module regfile_latch (
    input  logic        clk,
    input  logic        we,
    input  logic [4:0]  waddr,
    input  logic [31:0] wdata,
    input  logic [4:0]  raddr1,
    output logic [31:0] rdata1,
    input  logic [4:0]  raddr2,
    output logic [31:0] rdata2
);
    // 写数据先打一拍：锁存器透明的那半个周期里，它的输入必须稳住不动
    logic [31:0] wdata_q;
    always_ff @(posedge clk) wdata_q <= wdata;

    logic [31:1][31:0] words;          // x1 … x31；x0 不占存储

    for (genvar i = 1; i < 32; i++) begin : g_word
        logic gclk;
        icg u_icg (.clk (clk), .en (we && waddr == 5'(i)), .gclk (gclk));
        always_latch
            if (gclk) words[i] = wdata_q;
    end

    assign rdata1 = (raddr1 == 5'd0) ? 32'd0 : words[raddr1];
    assign rdata2 = (raddr2 == 5'd0) ? 32'd0 : words[raddr2];
endmodule

// 时钟门控：clk 为低时把 en 锁住，再和 clk 相与。综合时直接用库里的门控单元：
// sky130 的 dlclkp，ICsprout55 的 CKGT（TE 是测试时强制打开时钟用的，这里接 0）。
module icg (
    input  logic clk,
    input  logic en,
    output logic gclk
);
`ifdef SKY130
    sky130_fd_sc_hd__dlclkp_1 u_cell (.CLK (clk), .GATE (en), .GCLK (gclk));
`elsif ICS55
    CKGTX1_9TSVT u_cell (.CK (clk), .E (en), .TE (1'b0), .Q (gclk));
`else
    logic en_l;
    always_latch
        if (!clk) en_l = en;
    assign gclk = clk & en_l;
`endif
endmodule
