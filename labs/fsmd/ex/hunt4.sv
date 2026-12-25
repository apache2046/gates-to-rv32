// 找错之四。一个 2N 位的计数器，en 为 1 的时钟沿加 1。为了让时钟跑得快，拆成高低两半，各 N 位；
// 低半边给高半边的进位先存进一个触发器，加法链就只有原来的一半长。
//
// 现象：几十万个周期里，只错几个周期。找出原因，改好它。
// 换成更小的位宽运行：make ex-hunt4 N=4（N 不大于 8 时才记波形，不然文件太大）
// 检查：make grade-hunt4
module hunt4 #(
    parameter int N = 16                    // 半边有几位，不小于 2
) (
    input  logic           clk,
    input  logic           rst,
    input  logic           en,
    output logic [2*N-1:0] count
);
    logic [N-1:0] lo, hi;
    logic         carry;                    // 低半边满了，该给高半边进一

    always_ff @(posedge clk) begin
        if (rst) begin
            lo    <= '0;
            hi    <= '0;
            carry <= 1'b0;
        end else if (en) begin
            lo    <= lo + 1'b1;
            carry <= (lo == '1);
            if (carry) hi <= hi + 1'b1;
        end
    end

    assign count = {hi, lo};
endmodule
