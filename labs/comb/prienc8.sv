// 8 位优先编码器：找出 req 里编号最大的那个 1
// valid 表示“至少有一个请求”；一个请求都没有时 idx 为 0
module prienc8 (
    input  logic [7:0] req,
    output logic [2:0] idx,
    output logic       valid
);
    always_comb begin
        idx   = 3'd0;
        valid = 1'b0;
        // 从低位到高位扫一遍。后写的覆盖先写的，所以最后留下的是最高位
        for (int i = 0; i < 8; i++) begin
            if (req[i]) begin
                idx   = 3'(i);
                valid = 1'b1;
            end
        end
    end
endmodule
