// 练习 testpoint：两个 32 位数相等吗？
// 功能是对的，但随机输入几乎测不动它。给它加上观测点 tp（只在测试时看，最多四根线），
// 让 4096 组随机输入能测出至少 90% 的故障。eq 的功能不许变。
module eq32 (
    input  logic [31:0] a,
    input  logic [31:0] b,
    output logic        eq,
    output logic [3:0]  tp
);
    assign eq = (a == b);

    // 在这里决定把里面的哪四根线引出来
    assign tp = 4'b0000;
endmodule
