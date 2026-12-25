// 练习 onehot：编号和独热码互相转换
//   en = 1 时 hot 的第 bin 位为 1，其余为 0；en = 0 时 hot 全 0
//   valid 为 1，当且仅当 hot_in 恰好有一位是 1；这时 bin_out 是那一位的编号。valid 为 0 时 bin_out 为 0
module onehot (
    input  logic       en,
    input  logic [2:0] bin,
    output logic [7:0] hot,

    input  logic [7:0] hot_in,
    output logic [2:0] bin_out,
    output logic       valid
);
    always_comb begin
        hot = '0;               // 补全
    end

    always_comb begin
        bin_out = '0;           // 补全
        valid   = |hot_in;      // 不对：两位同时为 1 时也成了“有效”
    end
endmodule
