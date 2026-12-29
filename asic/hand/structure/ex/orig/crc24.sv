// CRC-24（多项式 0x864cfb），高位先走，一次 8 位。next 是把 data 送进去以后的新状态
// 检查练习 crc24 时拿来对照的一份：一位一位地算。不要改它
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
