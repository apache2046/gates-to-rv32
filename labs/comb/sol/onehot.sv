// 编号和独热码互相转换
module onehot (
    input  logic       en,
    input  logic [2:0] bin,
    output logic [7:0] hot,

    input  logic [7:0] hot_in,
    output logic [2:0] bin_out,
    output logic       valid
);
    always_comb begin
        hot = '0;
        if (en) hot[bin] = 1'b1;
    end

    always_comb begin
        bin_out = '0;
        // x & (x - 1) 会抹掉最低的那个 1。抹掉一个之后什么都不剩，说明本来恰好只有一个
        valid = (hot_in != 8'd0) && ((hot_in & (hot_in - 8'd1)) == 8'd0);
        for (int i = 0; i < 8; i++)
            if (valid && hot_in[i]) bin_out = bin_out | 3'(i);    // 只有一位是 1，不必分先后
    end
endmodule
