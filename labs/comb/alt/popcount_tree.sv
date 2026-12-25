// 数一数 32 位里有几个 1，写法二：两两相加，像淘汰赛一样分五轮
module popcount (
    input  logic [31:0] d,
    output logic [5:0]  n
);
    logic [15:0][1:0] s2;           // 每 2 位里有几个 1
    logic [7:0][2:0]  s4;           // 每 4 位
    logic [3:0][3:0]  s8;           // 每 8 位
    logic [1:0][4:0]  s16;          // 每 16 位

    always_comb begin
        for (int i = 0; i < 16; i++) s2[i]  = 2'(d[2*i])   + 2'(d[2*i+1]);
        for (int i = 0; i < 8;  i++) s4[i]  = 3'(s2[2*i])  + 3'(s2[2*i+1]);
        for (int i = 0; i < 4;  i++) s8[i]  = 4'(s4[2*i])  + 4'(s4[2*i+1]);
        for (int i = 0; i < 2;  i++) s16[i] = 5'(s8[2*i])  + 5'(s8[2*i+1]);
        n = 6'(s16[0]) + 6'(s16[1]);
    end
endmodule
