// 仿真和电路不一致的例子之二：一个忘了复位的寄存器，被 if 悄悄当成了 0。
// mode 决定计数器每拍加 1 还是加 2；只有 set 为 1 时才给它赋值。
module xopt (
    input  logic       clk,
    input  logic       rst,
    input  logic       set,
    input  logic       fast,
    output logic [3:0] q
);
    logic mode;                                 // 没有复位：上电时是随机值，仿真里是 x

    always_ff @(posedge clk) begin
        if (set) mode <= fast;

        if (rst)       q <= '0;
        else if (mode) q <= q + 4'd2;           // mode 是 x 时，仿真器的 if 走 else 那一支
        else           q <= q + 4'd1;
    end
endmodule
