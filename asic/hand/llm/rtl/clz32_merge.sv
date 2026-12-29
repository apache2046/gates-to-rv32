// 从底下往上合：每两位先算出“全是 0 吗”和“第一个 1 在哪”，再两块两块地合。
module clz32 (
    input  logic [31:0] x,
    output logic [5:0]  n
);
    logic [15:0] z1, a0;
    logic [7:0]  z2;
    logic [7:0][1:0] a1;
    logic [3:0]  z3;
    logic [3:0][2:0] a2;
    logic [1:0]  z4;
    logic [1:0][3:0] a3;
    always_comb begin
        for (int i = 0; i < 16; i++) begin
            z1[i] = ~(x[2*i+1] | x[2*i]);
            a0[i] = ~x[2*i+1];
        end
        for (int i = 0; i < 8; i++) begin
            z2[i] = z1[2*i+1] & z1[2*i];
            a1[i] = {z1[2*i+1], z1[2*i+1] ? a0[2*i] : a0[2*i+1]};
        end
        for (int i = 0; i < 4; i++) begin
            z3[i] = z2[2*i+1] & z2[2*i];
            a2[i] = {z2[2*i+1], z2[2*i+1] ? a1[2*i] : a1[2*i+1]};
        end
        for (int i = 0; i < 2; i++) begin
            z4[i] = z3[2*i+1] & z3[2*i];
            a3[i] = {z3[2*i+1], z3[2*i+1] ? a2[2*i] : a2[2*i+1]};
        end
        n[5]   = z4[1] & z4[0];
        n[4:0] = {z4[1], z4[1] ? a3[0] : a3[1]} & {5{~n[5]}};
    end
endmodule
