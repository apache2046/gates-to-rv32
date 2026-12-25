// 八个 16 位数相加。现在是一口气加完：七次加法全在两级寄存器之间。
// 请改成三级流水的加法树：每一级两两相加，每一级后面存一次。
// 要求：结果隔 4 个上升沿出来（现在是 2 个），每个周期都能送进一组新的数；最高频率的中位数不低于 150 MHz
module addtree (
    input  logic         clk,
    input  logic [127:0] x,                 // 八个 16 位数拼在一起，x[15:0] 是第 0 个
    output logic [18:0]  sum
);
    logic [127:0] q;
    logic [18:0]  s;

    always_ff @(posedge clk) q <= x;

    always_comb begin
        s = 19'(q[15:0]);
        for (int i = 1; i < 8; i++) s = s + 19'(q[16*i +: 16]);
    end

    always_ff @(posedge clk) sum <= s;
endmodule
