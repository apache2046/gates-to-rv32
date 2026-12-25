// 数一数 32 位里有几个 1
module popcount (
    input  logic [31:0] d,
    output logic [5:0]  n
);
    logic [4:0] cnt;
    always_comb begin
        cnt = 5'd0;
        for (int i = 0; i < 32; i++) cnt = cnt + 5'(d[i]);
        n = 6'(cnt);
    end
endmodule
