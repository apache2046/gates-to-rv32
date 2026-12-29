// CRC-32，一次 32 位：每一位列成一个式子，掩码里的 1 说明用到 x 的哪几位。由 crc.py 生成
module crc32 (
    input  logic [31:0] crc,
    input  logic [31:0] data,
    output logic [31:0] next
);
    logic [31:0] x;
    assign x = crc[31:0] ^ data;
    assign next[0] = ^(x & 32'h04d101df);
    assign next[1] = ^(x & 32'h09a203be);
    assign next[2] = ^(x & 32'h1344077d);
    assign next[3] = ^(x & 32'h26880efa);
    assign next[4] = ^(x & 32'h4d101df4);
    assign next[5] = ^(x & 32'h9a203be9);
    assign next[6] = ^(x & 32'h3091760d);
    assign next[7] = ^(x & 32'h6122ec1a);
    assign next[8] = ^(x & 32'hc245d835);
    assign next[9] = ^(x & 32'h805ab1b5);
    assign next[10] = ^(x & 32'h046462b5);
    assign next[11] = ^(x & 32'h08c8c56a);
    assign next[12] = ^(x & 32'h11918ad4);
    assign next[13] = ^(x & 32'h232315a9);
    assign next[14] = ^(x & 32'h46462b53);
    assign next[15] = ^(x & 32'h8c8c56a6);
    assign next[16] = ^(x & 32'h1dc9ac92);
    assign next[17] = ^(x & 32'h3b935924);
    assign next[18] = ^(x & 32'h7726b249);
    assign next[19] = ^(x & 32'hee4d6493);
    assign next[20] = ^(x & 32'hd84bc8f9);
    assign next[21] = ^(x & 32'hb446902d);
    assign next[22] = ^(x & 32'h6c5c2184);
    assign next[23] = ^(x & 32'hd8b84309);
    assign next[24] = ^(x & 32'hb5a187cc);
    assign next[25] = ^(x & 32'h6f920e46);
    assign next[26] = ^(x & 32'hdf241c8c);
    assign next[27] = ^(x & 32'hba9938c7);
    assign next[28] = ^(x & 32'h71e37051);
    assign next[29] = ^(x & 32'he3c6e0a3);
    assign next[30] = ^(x & 32'hc35cc098);
    assign next[31] = ^(x & 32'h826880ef);
endmodule
