// 练习 rst_sync 的一份错误答案，用来检验测试台：make ex-rst_sync DUT=bugs/rst_sync__sync.sv
module rst_sync (
    input  logic clk,
    input  logic arst_n,
    output logic rst
);
    logic m = 1'b1;
    initial rst = 1'b1;
    always_ff @(posedge clk) begin
        m   <= !arst_n;
        rst <= m;
    end
endmodule
