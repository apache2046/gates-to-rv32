// 组合环：y 的值取决于 y 自己，中间没有任何寄存器
module loop (
    input  logic en,
    output logic y
);
    assign y = en & ~y;
endmodule
