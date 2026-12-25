// 练习 rst_sync 的一份错误答案，用来检验测试台：make ex-rst_sync DUT=bugs/rst_sync__one.sv
module rst_sync (
    input  logic clk,
    input  logic arst_n,
    output logic rst
);
    always_ff @(posedge clk or negedge arst_n) begin
        if (!arst_n) rst <= 1'b1;
        else         rst <= 1'b0;
    end
endmodule
