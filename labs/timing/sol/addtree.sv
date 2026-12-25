// 八个 16 位数相加，三级流水的加法树：8 个 → 4 个 → 2 个 → 1 个
module addtree (
    input  logic         clk,
    input  logic [127:0] x,
    output logic [18:0]  sum
);
    logic [127:0] q;
    logic [67:0]  s1;               // 4 个 17 位：两个 16 位数的和最多 17 位
    logic [35:0]  s2;               // 2 个 18 位

    always_ff @(posedge clk) begin
        q <= x;
        for (int i = 0; i < 4; i++)
            s1[17*i +: 17] <= {1'b0, q[32*i +: 16]} + {1'b0, q[32*i+16 +: 16]};
        for (int i = 0; i < 2; i++)
            s2[18*i +: 18] <= {1'b0, s1[34*i +: 17]} + {1'b0, s1[34*i+17 +: 17]};
        sum <= {1'b0, s2[17:0]} + {1'b0, s2[35:18]};
    end
endmodule
