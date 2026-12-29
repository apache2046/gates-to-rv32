// CRC-24（多项式 0x864cfb），高位先走，一次 8 位。next 是把 data 送进去以后的新状态
// 要并 8 位数据，24 行异或共享以后只剩 25 个，再和移过来的 16 位合并
module crc24 (
    input  logic [23:0] crc,
    input  logic [7:0]  data,
    output logic [23:0] next
);
    logic [7:0] s;
    logic t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12,
          t13, t14, t15, t16, t17, t18, t19, t20, t21, t22, t23, t24;
    assign s = crc[23:16] ^ data;
    assign t0 = s[0] ^ s[4];
    assign t1 = s[1] ^ s[5];
    assign t2 = s[2] ^ s[6];
    assign t3 = s[7] ^ t2;
    assign t4 = s[0] ^ s[6];
    assign t5 = s[6] ^ t1;
    assign t6 = s[3] ^ s[7];
    assign t7 = s[5] ^ t0;
    assign t8 = s[4] ^ t3;
    assign t9 = s[1] ^ s[7];
    assign t10 = s[3] ^ t4;
    assign t11 = t5 ^ t6;
    assign t12 = t3 ^ t7;
    assign t13 = t5 ^ t12;
    assign t14 = t13 ^ s[4];
    assign t15 = s[3] ^ t8;
    assign t16 = t7 ^ t6;
    assign t17 = t9 ^ t16;
    assign t18 = t17 ^ s[2];
    assign t19 = t1 ^ s[3];
    assign t20 = t14 ^ t19;
    assign t21 = s[5] ^ t18;
    assign t22 = t19 ^ t2;
    assign t23 = t15 ^ t16;
    assign t24 = t18 ^ t6;
    assign next = {t21, s[4], t6, t3, t5, t7, t14, t15,
                   t22, t24, t2, t1, t0, t13, t8, t11,
                   t12, t23, t20, t10, t17, t9, t4, t18} ^ {crc[15:0], 8'h00};
endmodule
