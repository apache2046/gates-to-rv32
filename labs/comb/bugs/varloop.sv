// 只数低 n 位里有几个 1，n 是输入
module varloop (
    input  logic [7:0] d,
    input  logic [3:0] n,
    output logic [3:0] cnt
);
    always_comb begin
        cnt = 4'd0;
        for (int i = 0; i < n; i++) cnt = cnt + 4'(d[i]);
    end
endmodule
