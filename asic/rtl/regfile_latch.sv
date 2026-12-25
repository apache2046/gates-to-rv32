// 用锁存器搭的寄存器堆。端口和行为与 cpu/common/regfile.sv 相同（没有 BYPASS）：
// 32 个 32 位寄存器，x0 恒为 0，两个组合读口，一个写口。
//
//   第 N 拍          we、waddr、wdata 给出来；每个字前面的时钟门控单元在 clk 为低的后半拍锁住“这一拍写不写我”
//   第 N+1 拍的开头  写数据被打进 wdata_q；被选中的那个字的 gclk 在前半拍为高，它的 32 个锁存器透明，存进 wdata_q
//
// 所以新值和触发器版一样，在第 N+1 拍就能读到，只是要在拍子里多等一会儿：wdata_q 的时钟到输出，再加穿过锁存器的延迟。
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

    logic [31:0][31:0] words;
    assign words[0] = 32'd0;               // x0 不占存储

    for (genvar i = 1; i < 32; i++) begin : g_word
        logic        gclk;
        logic [31:0] q;
        icg u_icg (.clk (clk), .en (we && waddr == 5'(i)), .gclk (gclk));
        always_latch
            if (gclk) q = wdata_q;
        assign words[i] = q;
    end

    assign rdata1 = words[raddr1];
    assign rdata2 = words[raddr2];
endmodule
