// 边界扫描单元：夹在芯片的一个引脚和内部电路之间，平时直通。
//   capture = 1  把经过的值抄下来          shift = 1  和相邻的单元连成移位寄存器，移一位
//   update  = 1  把移进来的值交给输出级    mode  = 1  输出改由输出级决定，内部电路说了不算
module bscell (
    input  logic tck,
    input  logic capture,
    input  logic shift,
    input  logic update,
    input  logic mode,
    input  logic si,               // 上一个单元
    output logic so,               // 下一个单元
    input  logic din,              // 正常的信号从这里进
    output logic dout              // 从这里出
);
    logic hold;                    // 输出级：移位的时候它不动，引脚上才不会乱跳

    always_ff @(posedge tck) begin
        if (capture)    so <= din;
        else if (shift) so <= si;
    end

    always_ff @(posedge tck) begin
        if (update) hold <= so;
    end

    assign dout = mode ? hold : din;
endmodule
