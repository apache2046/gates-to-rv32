// 优先编码器：最低位的那个 1 在第几位。casez 里的 ? 表示这一位不看
module prienc (
    input  logic [3:0] req,
    output logic [1:0] idx,
    output logic       found
);
    always_comb begin
        idx   = 2'd0;                           // 先给默认值：下面没有写到的情况就用它
        found = 1'b1;
        casez (req)
            4'b???1: idx = 2'd0;                // 从上往下比，先对上的算数
            4'b??10: idx = 2'd1;
            4'b?100: idx = 2'd2;
            4'b1000: idx = 2'd3;
            default: found = 1'b0;
        endcase
    end
endmodule
