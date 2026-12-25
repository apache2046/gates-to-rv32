// N 个输入、1 个输出的一个乱七八糟的函数：真值表是随便写的 256 位，找不出规律，工具没有便宜可占。
module fn #(
    parameter int N = 6                             // 4 – 8
) (
    input  logic [N-1:0] a,
    output logic         y
);
    localparam logic [255:0] TABLE = 256'h9b2e51c70f3ad846_1c5a7e90b3d2f864_e8c1a50f7b369d24_570dce1b82f4a693;
    assign y = TABLE[8'(a)];
endmodule
