// 练习 bank：手上只有 512 × 32 的单口宏，用四块拼出 2048 × 32。
// 接口和 rtl/mem_1rw.sv 一样：一个周期里要么读，要么写；en 是 0，或者在写，rdata 都保持上一次读到的值。
// 宏自己也是这样：men 是 0，或者在写，dout 不变。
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

    // 要补的部分：men 怎么选，rdata 取自哪一块。现在这样能编译，但是不对
    assign men   = {4{en}};
    assign rdata = q[0];

    for (genvar k = 0; k < 4; k++) begin : g_bank
        macro_512x32 u_mem (.clk, .men(men[k]), .wen(we != 4'd0),
                            .addr(addr[8:0]), .din(wdata),
                            .bm(mask), .dout(q[k]));
    end
endmodule
