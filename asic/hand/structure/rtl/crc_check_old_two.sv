// CRC-32 检查器，每个周期 32 位。原来的状态：c' = M c ^ (M d)，M d 提前一个周期算好。由 crc.py 生成
module crc_check (
    input  logic        clk,
    input  logic        rst,          // 1：这个字是新的一包的开头
    input  logic [31:0] data,         // 每个周期一个字
    output logic        ok            // 到这里为止的数据，末尾 4 个字节正好是前面的 CRC
);
    logic [31:0] c, w;
    logic        first;
    always_ff @(posedge clk) begin
        first <= rst;
        ok    <= c == 32'hdebb20e3;
        w[0] <= ^(data & 32'h04d101df);
        w[1] <= ^(data & 32'h09a203be);
        w[2] <= ^(data & 32'h1344077d);
        w[3] <= ^(data & 32'h26880efa);
        w[4] <= ^(data & 32'h4d101df4);
        w[5] <= ^(data & 32'h9a203be9);
        w[6] <= ^(data & 32'h3091760d);
        w[7] <= ^(data & 32'h6122ec1a);
        w[8] <= ^(data & 32'hc245d835);
        w[9] <= ^(data & 32'h805ab1b5);
        w[10] <= ^(data & 32'h046462b5);
        w[11] <= ^(data & 32'h08c8c56a);
        w[12] <= ^(data & 32'h11918ad4);
        w[13] <= ^(data & 32'h232315a9);
        w[14] <= ^(data & 32'h46462b53);
        w[15] <= ^(data & 32'h8c8c56a6);
        w[16] <= ^(data & 32'h1dc9ac92);
        w[17] <= ^(data & 32'h3b935924);
        w[18] <= ^(data & 32'h7726b249);
        w[19] <= ^(data & 32'hee4d6493);
        w[20] <= ^(data & 32'hd84bc8f9);
        w[21] <= ^(data & 32'hb446902d);
        w[22] <= ^(data & 32'h6c5c2184);
        w[23] <= ^(data & 32'hd8b84309);
        w[24] <= ^(data & 32'hb5a187cc);
        w[25] <= ^(data & 32'h6f920e46);
        w[26] <= ^(data & 32'hdf241c8c);
        w[27] <= ^(data & 32'hba9938c7);
        w[28] <= ^(data & 32'h71e37051);
        w[29] <= ^(data & 32'he3c6e0a3);
        w[30] <= ^(data & 32'hc35cc098);
        w[31] <= ^(data & 32'h826880ef);
        c[0] <= (first ? 1'b1 : ^(c & 32'h04d101df)) ^ w[0];
        c[1] <= (first ? 1'b1 : ^(c & 32'h09a203be)) ^ w[1];
        c[2] <= (first ? 1'b0 : ^(c & 32'h1344077d)) ^ w[2];
        c[3] <= (first ? 1'b0 : ^(c & 32'h26880efa)) ^ w[3];
        c[4] <= (first ? 1'b0 : ^(c & 32'h4d101df4)) ^ w[4];
        c[5] <= (first ? 1'b1 : ^(c & 32'h9a203be9)) ^ w[5];
        c[6] <= (first ? 1'b1 : ^(c & 32'h3091760d)) ^ w[6];
        c[7] <= (first ? 1'b1 : ^(c & 32'h6122ec1a)) ^ w[7];
        c[8] <= (first ? 1'b0 : ^(c & 32'hc245d835)) ^ w[8];
        c[9] <= (first ? 1'b0 : ^(c & 32'h805ab1b5)) ^ w[9];
        c[10] <= (first ? 1'b0 : ^(c & 32'h046462b5)) ^ w[10];
        c[11] <= (first ? 1'b0 : ^(c & 32'h08c8c56a)) ^ w[11];
        c[12] <= (first ? 1'b0 : ^(c & 32'h11918ad4)) ^ w[12];
        c[13] <= (first ? 1'b1 : ^(c & 32'h232315a9)) ^ w[13];
        c[14] <= (first ? 1'b0 : ^(c & 32'h46462b53)) ^ w[14];
        c[15] <= (first ? 1'b0 : ^(c & 32'h8c8c56a6)) ^ w[15];
        c[16] <= (first ? 1'b1 : ^(c & 32'h1dc9ac92)) ^ w[16];
        c[17] <= (first ? 1'b1 : ^(c & 32'h3b935924)) ^ w[17];
        c[18] <= (first ? 1'b0 : ^(c & 32'h7726b249)) ^ w[18];
        c[19] <= (first ? 1'b1 : ^(c & 32'hee4d6493)) ^ w[19];
        c[20] <= (first ? 1'b1 : ^(c & 32'hd84bc8f9)) ^ w[20];
        c[21] <= (first ? 1'b1 : ^(c & 32'hb446902d)) ^ w[21];
        c[22] <= (first ? 1'b0 : ^(c & 32'h6c5c2184)) ^ w[22];
        c[23] <= (first ? 1'b1 : ^(c & 32'hd8b84309)) ^ w[23];
        c[24] <= (first ? 1'b0 : ^(c & 32'hb5a187cc)) ^ w[24];
        c[25] <= (first ? 1'b1 : ^(c & 32'h6f920e46)) ^ w[25];
        c[26] <= (first ? 1'b1 : ^(c & 32'hdf241c8c)) ^ w[26];
        c[27] <= (first ? 1'b1 : ^(c & 32'hba9938c7)) ^ w[27];
        c[28] <= (first ? 1'b1 : ^(c & 32'h71e37051)) ^ w[28];
        c[29] <= (first ? 1'b0 : ^(c & 32'he3c6e0a3)) ^ w[29];
        c[30] <= (first ? 1'b1 : ^(c & 32'hc35cc098)) ^ w[30];
        c[31] <= (first ? 1'b1 : ^(c & 32'h826880ef)) ^ w[31];
    end
endmodule
