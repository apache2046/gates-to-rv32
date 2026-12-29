// 倒着来：16 除以 5 余 1，所以除以 5 的余数好求；减掉余数就除得尽，除得尽的除法等于乘以 5 的逆元（5 × 13 = 65，除以 32 余 1）。
module bcd8 (
    input  logic [7:0] x,
    output logic [1:0] h,
    output logic [3:0] t,
    output logic [3:0] o
);
    logic [4:0] s, q;
    logic [2:0] r;
    logic [3:0] p;
    always_comb begin
        s = 5'(x[7:5]) + 5'(x[4:1]);                                   // x 去掉最低位，写成十六进制，数字相加
        r = 3'(s >= 20 ? s - 5'd20 : s >= 15 ? s - 5'd15 : s >= 10 ? s - 5'd10 : s >= 5 ? s - 5'd5 : s);
        q = 5'((x[5:1] - 5'(r)) * 5'd13);                              // 商，0 到 25
        p = q[4:1];
        h = p >= 10 ? 2'd2 : p >= 5 ? 2'd1 : 2'd0;
        t = {3'(p >= 10 ? p - 4'd10 : p >= 5 ? p - 4'd5 : p), q[0]};
        o = {r, x[0]};
    end
endmodule
