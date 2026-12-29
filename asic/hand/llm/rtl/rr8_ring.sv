// 一条链走一遍：起点以上一个请求也没有，就从 0 开始放行；走到起点再放行一次；谁先有请求谁拿走。
module rr8 (
    input  logic [7:0] req,
    input  logic [2:0] ptr,
    output logic [7:0] gnt
);
    logic go;
    always_comb begin
        go = ~|(req & (8'hff << ptr));
        for (int k = 0; k < 8; k++) begin
            go     = go | (ptr == 3'(k));
            gnt[k] = go & req[k];
            go     = go & ~req[k];
        end
    end
endmodule
