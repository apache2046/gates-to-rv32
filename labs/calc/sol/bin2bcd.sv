// 二进制变成十进制的各位数字（double dabble）：从最高位开始，一位一位地移进来，
// 每次左移之前，凡是大于等于 5 的那一位十进制数字先加 3
module bin2bcd (
    input  logic [15:0]     bin,
    output logic [4:0][3:0] bcd         // 65535 有五位，bcd[0] 是个位
);
    logic [19:0] r [17];                // r[16] 全 0，r[i] 是移进了 bin[15:i] 之后的样子

    assign r[16] = 20'd0;
    for (genvar i = 15; i >= 0; i--) begin : g_step
        logic [19:0] fixed;
        for (genvar d = 0; d < 5; d++) begin : g_digit
            logic [3:0] x;
            assign x = r[i+1][4*d +: 4];
            assign fixed[4*d +: 4] = (x >= 4'd5) ? x + 4'd3 : x;
        end
        assign r[i] = (fixed << 1) | 20'(bin[i]);       // 左移一位，右边落下 bin 的下一位
    end
    assign bcd = r[0];
endmodule
