// 先把最高的 1 往下抹开，变成 000111…1 的样子，再数它有多高。
module clz32 (
    input  logic [31:0] x,
    output logic [5:0]  n
);
    logic [31:0] t;
    always_comb begin
        t[31] = x[31];
        for (int i = 30; i >= 0; i--) t[i] = t[i+1] | x[i];
        n[5] = ~t[0];
        n[4] = ~t[16] & t[0];
        n[3] = (t[16] ? ~t[24] : ~t[8]) & t[0];
        n[2] = (t[16] ? (t[24] ? ~t[28] : ~t[20]) : (t[8] ? ~t[12] : ~t[4])) & t[0];
        n[1] = 1'b0;
        n[0] = 1'b0;
        for (int i = 0; i < 16; i++) n[1] = n[1] | (i % 2 == 0 & t[2*i] & ~t[2*i+2 > 31 ? 31 : 2*i+2] & 2*i+2 <= 31);
        for (int i = 0; i < 32; i += 2) n[0] = n[0] | (t[i] & ~t[i+1]);
    end
endmodule
