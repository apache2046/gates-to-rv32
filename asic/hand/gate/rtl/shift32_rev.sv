// 同一个移位器，换一种写法：只有一个右移，左移靠首尾各颠倒一次
module shift32 (
    input  logic [31:0] a,
    input  logic [4:0]  sh,
    input  logic        left, arith,
    output logic [31:0] y
);
    logic [31:0] in, out;
    always_comb for (int i = 0; i < 32; i++) in[i] = left ? a[31-i] : a[i];
    assign out = 32'($signed({arith && !left && a[31], in}) >>> sh);
    always_comb for (int i = 0; i < 32; i++) y[i] = left ? out[31-i] : out[i];
endmodule
