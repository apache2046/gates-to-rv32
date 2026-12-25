// 复位同步器：复位立刻生效，不等时钟；撤销则对齐到 clk 的沿。每个时钟域放一个
module rst_sync (
    input  logic clk,
    input  logic arst,                          // 来自按键或上电电路，和 clk 无关，高有效
    output logic rst                            // 给这个时钟域里所有的触发器用
);
    logic [1:0] ff;

    always_ff @(posedge clk or posedge arst) begin
        if (arst) ff <= 2'b11;
        else      ff <= {ff[0], 1'b0};          // 撤销之后，0 一级一级移进来
    end

    assign rst = ff[1];
endmodule
