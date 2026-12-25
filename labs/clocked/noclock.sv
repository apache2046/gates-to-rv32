// 没有时钟的“计数器”：把加 1 的结果直接接回自己的输入。
// #1 … #4 是假装的门延迟：进位从低位往高位走，越高的位越晚算好。只能仿真，不能综合
`timescale 1ns/1ps
module noclock (
    input  logic       en,
    output logic [3:0] q
);
    logic [3:0] next;
    assign next = en ? q + 4'd1 : 4'd0;
    assign #1 q[0] = next[0];
    assign #2 q[1] = next[1];
    assign #3 q[2] = next[2];
    assign #4 q[3] = next[3];
endmodule
