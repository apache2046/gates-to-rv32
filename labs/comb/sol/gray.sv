// 4 位二进制和格雷码互相转换
module gray (
    input  logic [3:0] bin,
    output logic [3:0] g,
    input  logic [3:0] g_in,
    output logic [3:0] bin_out
);
    // 每一位和它左边那一位比：不同就是 1。最高位左边补 0
    assign g = bin ^ (bin >> 1);

    // 反过来要从最高位开始还原：先知道左边那一位，才知道这一位
    always_comb begin
        bin_out[3] = g_in[3];
        for (int i = 2; i >= 0; i--) bin_out[i] = bin_out[i+1] ^ g_in[i];
    end
endmodule
