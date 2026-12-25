// s2p 的参考答案：移位寄存器收位，计数器数位，收满时整体搬进输出寄存器
module s2p #(
    parameter int W = 8
) (
    input  logic         clk,
    input  logic         rst,
    input  logic         bit_valid,
    input  logic         bit_in,
    output logic         word_valid,
    output logic [W-1:0] word
);
    localparam int CW = $clog2(W);

    logic [W-2:0]  sh;                   // 先到的 W − 1 位；最后一位不用存，直接拼进结果
    logic [CW-1:0] cnt;                  // 这个字已经收了几位
    logic          last;

    assign last = bit_valid && (cnt == CW'(W - 1));

    always_ff @(posedge clk) begin
        if (rst)            cnt <= '0;   // 只有计数器和 word_valid 需要复位
        else if (last)      cnt <= '0;   // W 不是 2 的幂时，计数器不会自己绕回
        else if (bit_valid) cnt <= cnt + 1'b1;
    end

    always_ff @(posedge clk) begin
        if (bit_valid) sh <= (W-1)'({sh, bit_in});
        if (last)      word <= {sh, bit_in};     // 单独一组输出寄存器：下一个字移进来时，它不跟着动
    end

    always_ff @(posedge clk) begin
        if (rst) word_valid <= 1'b0;
        else     word_valid <= last;
    end
endmodule
