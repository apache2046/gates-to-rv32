// 循环次数取决于数据，综合时不知道该复制几份。要么改成次数固定的 for，要么分成很多拍做
// Yosys：报错
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    always_comb begin
        logic [7:0] t;
        y = '0;
        t = a;
        while (t != 0) begin
            y = y + 1;
            t = t >> 1;
        end
    end
endmodule
