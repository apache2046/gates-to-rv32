// 轮转仲裁：从 ptr 开始往上找第一个请求，到头了绕回 0。照这句话写。
module rr8 (
    input  logic [7:0] req,
    input  logic [2:0] ptr,
    output logic [7:0] gnt
);
    always_comb begin
        logic found;
        found = 1'b0;
        gnt   = '0;
        for (int i = 0; i < 8; i++) begin
            logic [2:0] k;
            k = ptr + 3'(i);
            if (!found && req[k]) begin
                gnt[k] = 1'b1;
                found  = 1'b1;
            end
        end
    end
endmodule
