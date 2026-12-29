// 余数：00 和 11 都表示 0。把 2 位全部取反，3 − v ≡ −v (mod 3)，正好是换个符号，所以取反不花门
module mod3 (
    input  logic [31:0] x,
    output logic [1:0]  r
);
    // 返回 −(a + b)：两位的加法，进位绕回最低位（4 ≡ 1），再取反
    function automatic logic [1:0] nadd(input logic [1:0] a, input logic [1:0] b);
        logic [2:0] s;
        s    = {1'b0, a} + {1'b0, b};
        nadd = ~(s[1:0] + {1'b0, s[2]});
    endfunction
    logic [1:0] n [31];
    always_comb begin
        for (int i = 0; i < 16; i++) n[15 + i] = x[2*i +: 2];
        for (int i = 14; i >= 0; i--) n[i] = nadd(n[2*i + 1], n[2*i + 2]);
    end
    // 四层，四个负号，抵消了。最后把 11 改回 00
    assign r = (n[0] == 2'b11) ? 2'b00 : n[0];
endmodule
