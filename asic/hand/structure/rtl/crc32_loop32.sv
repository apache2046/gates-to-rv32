// CRC-32，一次 32 位：最常见的写法，一位一位地推，循环 32 遍
module crc32 (
    input  logic [31:0] crc,
    input  logic [31:0] data,
    output logic [31:0] next
);
    always_comb begin
        next = crc;
        for (int i = 0; i < 32; i++)
            next = {1'b0, next[31:1]} ^ ((next[0] ^ data[i]) ? 32'hEDB8_8320 : 32'h0);
    end
endmodule
