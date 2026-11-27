// 练习 2.2：把 32 位字的 4 个字节顺序颠倒（大端 ↔ 小端）。
// 0x11223344 → 0x44332211。只许用切片和拼接。
module bswap32 (
    input  logic [31:0] d,
    output logic [31:0] y
);
    assign y = d;    // TODO
endmodule
