// 前导零计数：从最高位往下找第一个 1。全 0 时答案是 32。
module clz32 (
    input  logic [31:0] x,
    output logic [5:0]  n
);
    always_comb begin
        n = 6'd32;
        for (int i = 0; i < 32; i++)
            if (x[i]) n = 6'(31 - i);
    end
endmodule
