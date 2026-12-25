// 写错的版本：和正确的那一份只差一处
// 阵列里的一个单元：一个 8 × 8 位的乘法器，一个 32 位的累加器，还有几个“传给邻居”的寄存器。
//   a 从左边来，下个周期交给右边；b 从上面来，下个周期交给下面。累加和留在原地，所以叫“输出固定”。
//   op 跟着 a 一起走，说明这个周期做什么：
//     LOAD  把 a 从高处挤进累加器。低字节先来，挤四次，一个 32 位的偏置就装好了；旧的和也就被挤走了
//     MAC   累加器 += a × b
//   last = 1：这是最后一个乘加。下个周期把和抄进 res，累加器立刻可以去算下一组
//   shift = 1：所有单元的 res 串成一条链，每个周期往出口挪一格
module accel_pe (
    input  logic        clk,
    input  logic        rst,
    input  logic [7:0]  a_in,
    input  logic [7:0]  b_in,
    input  logic [1:0]  op_in,             // {MAC, LOAD}，两位都是 0 就是没有事做
    input  logic        last_in,
    output logic [7:0]  a_out,
    output logic [7:0]  b_out,
    output logic [1:0]  op_out,
    output logic        last_out,
    input  logic        shift,
    input  logic [31:0] res_in,
    output logic [31:0] res
);
    logic signed [15:0] prod;
    logic [31:0]        acc;
    assign prod = 16'(a_in * b_in);

    always_ff @(posedge clk) begin
        a_out  <= a_in;
        b_out  <= b_in;
        op_out <= rst ? 2'b00 : op_in;
        last_out <= !rst && last_in;

        if (op_in[0])      acc <= {a_in, acc[31:8]};
        else if (op_in[1]) acc <= acc + {{16{prod[15]}}, prod};

        if (last_out)   res <= acc;
        else if (shift) res <= res_in;
    end
endmodule
