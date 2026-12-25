// 单口同步存储器，用锁存器存：端口和 ram_ff.sv 完全相同。
// 每个字前面一个时钟门控单元；写数据先打一拍，在下一拍的前半拍穿过透明的锁存器（道理见 regfile_latch.sv）。
module ram_latch #(
    parameter  int WORDS = 64,
    parameter  int WIDTH = 32,
    localparam int AW    = $clog2(WORDS)
) (
    input  logic             clk,
    input  logic             en,
    input  logic             we,
    input  logic [AW-1:0]    addr,
    input  logic [WIDTH-1:0] wdata,
    output logic [WIDTH-1:0] rdata
);
    logic [WIDTH-1:0]            wdata_q;
    logic [WORDS-1:0][WIDTH-1:0] words;

    always_ff @(posedge clk)
        if (en && we) wdata_q <= wdata;

    for (genvar i = 0; i < WORDS; i++) begin : g_word
        logic             gclk;
        logic [WIDTH-1:0] q;
        icg u_icg (.clk (clk), .en (en && we && addr == AW'(i)), .gclk (gclk));
        always_latch
            if (gclk) q = wdata_q;
        assign words[i] = q;
    end

    always_ff @(posedge clk)
        if (en && !we) rdata <= words[addr];
endmodule
