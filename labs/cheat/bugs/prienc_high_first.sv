// 故意写错的一份，用来检验测试台
module prienc (
    input  logic [3:0] req,
    output logic [1:0] idx,
    output logic       found
);
    always_comb begin
        idx   = 2'd0;                           // 先给默认值：下面没有写到的情况就用它
        found = 1'b1;
        casez (req)
            4'b1???: idx = 2'd3;                // 从上往下比，先对上的算数
            4'b01??: idx = 2'd2;
            4'b001?: idx = 2'd1;
            4'b0001: idx = 2'd0;
            default: found = 1'b0;
        endcase
    end
endmodule
