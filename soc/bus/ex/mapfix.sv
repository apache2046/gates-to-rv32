// 练习：下面的译码器应当实现这张存储映射，可是四行里有三行的掩码写错了。只改 assign 那四行。
//   sel[0]  ROM    0x0000_0000 – 0x0000_3fff    16 KiB
//   sel[1]  UART   0x1000_0000 – 0x1000_0fff     4 KiB
//   sel[2]  SPI    0x1000_1000 – 0x1000_1fff     4 KiB
//   sel[3]  RAM    0x8000_0000 – 0x8000_ffff    64 KiB
// 其余的地址没有人认领，none = 1。
module mapfix (
    input  logic [31:0] addr,
    output logic [3:0]  sel,
    output logic        none
);
    assign sel[0] = (addr & 32'hffff_f000) == 32'h0000_0000;
    assign sel[1] = (addr & 32'hffff_0000) == 32'h1000_0000;
    assign sel[2] = (addr & 32'hffff_f000) == 32'h1000_1000;
    assign sel[3] = (addr & 32'hf000_0000) == 32'h8000_0000;
    assign none   = (sel == 4'b0000);
endmodule
