// 参考答案 bank：地址的高两位选块。读出来的数晚一个周期才到，
// 所以“读的是哪一块”也要记住一个周期；而且只在读的时候记：
// 写和空闲都不能碰它，不然 rdata 就保持不住了。
module bank (
    input  logic        clk,
    input  logic        en,
    input  logic [3:0]  we,             // 全 0 是读；哪一位是 1，就写哪个字节
    input  logic [10:0] addr,
    input  logic [31:0] wdata,
    output logic [31:0] rdata
);
    logic [3:0]  men;                   // 这个周期动用哪一块
    logic [31:0] q [4];                 // 四块各自的读出口
    logic [31:0] mask;
    assign mask = {{8{we[3]}}, {8{we[2]}}, {8{we[1]}}, {8{we[0]}}};

    logic [1:0] last;                   // 上一次读的是哪一块
    always_ff @(posedge clk)
        if (en && we == 4'd0) last <= addr[10:9];
    assign men   = 4'(en) << addr[10:9];
    assign rdata = q[last];

    for (genvar k = 0; k < 4; k++) begin : g_bank
        macro_512x32 u_mem (.clk, .men(men[k]), .wen(we != 4'd0),
                            .addr(addr[8:0]), .din(wdata),
                            .bm(mask), .dout(q[k]));
    end
endmodule
