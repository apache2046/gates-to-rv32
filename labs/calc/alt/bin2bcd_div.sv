// 二进制变成十进制的另一种写法：反复除以 10，每次的余数就是一位数字，从个位开始
module bin2bcd (
    input  logic [15:0]     bin,
    output logic [4:0][3:0] bcd
);
    logic [15:0] left [5];              // left[d] 是去掉最低 d 位数字以后剩下的数

    assign left[0] = bin;
    for (genvar d = 0; d < 5; d++) begin : g_digit
        if (d < 4) begin : g_next
            assign left[d+1] = left[d] / 16'd10;
        end
        assign bcd[d] = 4'(left[d] % 16'd10);
    end
endmodule
