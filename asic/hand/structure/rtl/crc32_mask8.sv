// CRC-32，一次 8 位：每一位列成一个式子，掩码里的 1 说明用到 x 的哪几位。由 crc.py 生成
module crc32 (
    input  logic [31:0] crc,
    input  logic [7:0] data,
    output logic [31:0] next
);
    logic [7:0] x;
    assign x = crc[7:0] ^ data;
    assign next[0] = ^(x & 8'h04) ^ crc[8];
    assign next[1] = ^(x & 8'h09) ^ crc[9];
    assign next[2] = ^(x & 8'h13) ^ crc[10];
    assign next[3] = ^(x & 8'h26) ^ crc[11];
    assign next[4] = ^(x & 8'h4d) ^ crc[12];
    assign next[5] = ^(x & 8'h9a) ^ crc[13];
    assign next[6] = ^(x & 8'h30) ^ crc[14];
    assign next[7] = ^(x & 8'h61) ^ crc[15];
    assign next[8] = ^(x & 8'hc2) ^ crc[16];
    assign next[9] = ^(x & 8'h80) ^ crc[17];
    assign next[10] = ^(x & 8'h04) ^ crc[18];
    assign next[11] = ^(x & 8'h08) ^ crc[19];
    assign next[12] = ^(x & 8'h11) ^ crc[20];
    assign next[13] = ^(x & 8'h23) ^ crc[21];
    assign next[14] = ^(x & 8'h46) ^ crc[22];
    assign next[15] = ^(x & 8'h8c) ^ crc[23];
    assign next[16] = ^(x & 8'h1d) ^ crc[24];
    assign next[17] = ^(x & 8'h3b) ^ crc[25];
    assign next[18] = ^(x & 8'h77) ^ crc[26];
    assign next[19] = ^(x & 8'hee) ^ crc[27];
    assign next[20] = ^(x & 8'hd8) ^ crc[28];
    assign next[21] = ^(x & 8'hb4) ^ crc[29];
    assign next[22] = ^(x & 8'h6c) ^ crc[30];
    assign next[23] = ^(x & 8'hd8) ^ crc[31];
    assign next[24] = ^(x & 8'hb5);
    assign next[25] = ^(x & 8'h6f);
    assign next[26] = ^(x & 8'hdf);
    assign next[27] = ^(x & 8'hba);
    assign next[28] = ^(x & 8'h71);
    assign next[29] = ^(x & 8'he3);
    assign next[30] = ^(x & 8'hc3);
    assign next[31] = ^(x & 8'h82);
endmodule
