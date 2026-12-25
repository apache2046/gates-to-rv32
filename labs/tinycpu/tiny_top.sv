// 处理器加上装着程序的 ROM，合起来才是一台完整的机器。综合和量频率用它
module tiny_top #(
    parameter FILE = "build/sum.hex"    // 不写类型：Yosys 自带的读入器不认 parameter string
) (
    input  logic       clk,
    input  logic       rst,
    output logic       out_valid,
    output logic [7:0] out_data
);
    logic [7:0] rom [16];
    logic [3:0] pc;

    initial $readmemh(FILE, rom);

    tinycpu cpu (
        .clk, .rst,
        .pc,
        .insn(rom[pc]),
        .out_valid, .out_data
    );
endmodule
