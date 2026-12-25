// 练习 testpoint 的参考答案：32 位分成四组，每组 8 位先各自比较，把四个结果引出来
module eq32 (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic        eq,
    output logic [3:0]  tp
);
    // 8 位恰好相等的机会是 1 / 256，4096 组里平均碰上 16 次；32 位要 2^32 组才碰上一次
    always_comb begin
        for (int i = 0; i < 4; i++) tp[i] = (a[8*i +: 8] == b[8*i +: 8]);
    end

    assign eq = &tp;
endmodule
