// CRC-24（多项式 0x864cfb），高位先走，一次 8 位。next 是把 data 送进去以后的新状态
// 这一份是对的，但综合出来太大。先把 8 位数据并进状态，再想想哪些异或可以只算一遍
module crc24 (
    input  logic [23:0] crc,
    input  logic [7:0]  data,
    output logic [23:0] next
);
    always_comb begin
        next = crc ^ {data, 16'h0000};
        for (int i = 0; i < 8; i++)
            next = {next[22:0], 1'b0} ^ (next[23] ? 24'h864cfb : 24'd0);
    end
endmodule
