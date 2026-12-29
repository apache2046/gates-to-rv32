// CRC-32 检查器，每个周期 32 位。原来的状态：c' = M (c ^ d)。由 crc.py 生成
module crc_check (
    input  logic        clk,
    input  logic        rst,          // 1：这个字是新的一包的开头
    input  logic [31:0] data,         // 每个周期一个字
    output logic        ok            // 到这里为止的数据，末尾 4 个字节正好是前面的 CRC
);
    logic [31:0] c, d;
    logic        first;
    wire [31:0] x = (first ? 32'hffffffff : c) ^ d;
    always_ff @(posedge clk) begin
        first <= rst;
        d     <= data;
        ok    <= c == 32'hdebb20e3;
        c[0] <= ^(x & 32'h04d101df);
        c[1] <= ^(x & 32'h09a203be);
        c[2] <= ^(x & 32'h1344077d);
        c[3] <= ^(x & 32'h26880efa);
        c[4] <= ^(x & 32'h4d101df4);
        c[5] <= ^(x & 32'h9a203be9);
        c[6] <= ^(x & 32'h3091760d);
        c[7] <= ^(x & 32'h6122ec1a);
        c[8] <= ^(x & 32'hc245d835);
        c[9] <= ^(x & 32'h805ab1b5);
        c[10] <= ^(x & 32'h046462b5);
        c[11] <= ^(x & 32'h08c8c56a);
        c[12] <= ^(x & 32'h11918ad4);
        c[13] <= ^(x & 32'h232315a9);
        c[14] <= ^(x & 32'h46462b53);
        c[15] <= ^(x & 32'h8c8c56a6);
        c[16] <= ^(x & 32'h1dc9ac92);
        c[17] <= ^(x & 32'h3b935924);
        c[18] <= ^(x & 32'h7726b249);
        c[19] <= ^(x & 32'hee4d6493);
        c[20] <= ^(x & 32'hd84bc8f9);
        c[21] <= ^(x & 32'hb446902d);
        c[22] <= ^(x & 32'h6c5c2184);
        c[23] <= ^(x & 32'hd8b84309);
        c[24] <= ^(x & 32'hb5a187cc);
        c[25] <= ^(x & 32'h6f920e46);
        c[26] <= ^(x & 32'hdf241c8c);
        c[27] <= ^(x & 32'hba9938c7);
        c[28] <= ^(x & 32'h71e37051);
        c[29] <= ^(x & 32'he3c6e0a3);
        c[30] <= ^(x & 32'hc35cc098);
        c[31] <= ^(x & 32'h826880ef);
    end
endmodule
