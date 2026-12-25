// 掩码里的 1 表示“这一位要比较”。一段 2^n 字节的地址，低 n 位随便，所以掩码的低 n 位是 0，其余全是 1。
module mapfix (
    input  logic [31:0] addr,
    output logic [3:0]  sel,
    output logic        none
);
    assign sel[0] = (addr & 32'hffff_c000) == 32'h0000_0000;     // 16 KiB = 2^14：低 14 位不看
    assign sel[1] = (addr & 32'hffff_f000) == 32'h1000_0000;     //  4 KiB = 2^12
    assign sel[2] = (addr & 32'hffff_f000) == 32'h1000_1000;
    assign sel[3] = (addr & 32'hffff_0000) == 32'h8000_0000;     // 64 KiB = 2^16
    assign none   = (sel == 4'b0000);
endmodule
