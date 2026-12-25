// 只留下最低位的那个 1，其余清零；也叫固定优先级仲裁：编号小的先得到授权
module lowbit #(
    parameter int N = 8
) (
    input  logic [N-1:0] req,
    output logic [N-1:0] gnt
);
    assign gnt = req & ~(req - 1'b1);           // 减一会把最低的 1 和它下面的 0 全部翻过来
endmodule
