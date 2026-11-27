// 3-8 译码器：en 有效时，8 根输出线里只有第 sel 根为 1（独热码）
module dec3to8 (
    input  logic       en,
    input  logic [2:0] sel,
    output logic [7:0] y
);
    always_comb begin
        y = 8'b0000_0000;           // 默认值：全部为 0
        if (en) y[sel] = 1'b1;      // 再把选中的那一位改成 1
    end
endmodule
