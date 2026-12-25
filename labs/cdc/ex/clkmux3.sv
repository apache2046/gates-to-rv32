// 练习 ★★★：三个时钟之间的无毛刺切换。
// want 是独热码，来自寄存器：want[i] 为 1 表示想要 clk_in[i]。两次改动之间隔得足够久，一定等得到上一次切换完成。
// 下面这个版本把时钟当普通信号选，切换时会有毛刺。照着 clkmux.sv 的办法改成三个时钟的。可以用 cells.sv 里的 dffr。
module clkmux3 (
    input  logic [2:0] clk_in,
    input  logic       rst_n,               // 异步复位
    input  logic [2:0] want,
    output logic       clk_out
);
    assign clk_out = rst_n && |(clk_in & want);
endmodule
