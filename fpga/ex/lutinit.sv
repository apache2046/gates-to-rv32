// 三张查找表，真值表由你来填。四个输入拼成一个数 {d, c, b, a}，它是几，就取真值表的第几位。
module lutinit (
    input  logic [3:0] in,                      // {d, c, b, a}：a 是最低位
    output logic       mux,                     // c = 1 时等于 b，否则等于 a；和 d 无关
    output logic       odd,                     // 四个输入里 1 的个数是奇数
    output logic       maj                      // d = 0，并且 a、b、c 里至少有两个 1
);
    localparam logic [15:0] MUX = 16'h0000;         // 改这三个数
    localparam logic [15:0] ODD = 16'h0000;
    localparam logic [15:0] MAJ = 16'h0000;
    assign mux = MUX[in];
    assign odd = ODD[in];
    assign maj = MAJ[in];
endmodule
