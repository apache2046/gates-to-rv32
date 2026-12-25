// y 的值取决于 y 自己，中间没有任何寄存器
`timescale 1ns/1ps
module loop (
    input  logic en,
    output logic y
);
`ifdef DELAY
    assign #1 y = en & ~y;          // 给它 1 ns 的门延迟，好在波形里看清楚
`else
    assign y = en & ~y;
`endif
endmodule
