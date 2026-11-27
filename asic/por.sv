// 第 16 章 fpga/top.sv 里的上电复位，单独拿出来：一个 4 位计数器，靠“触发器的初值是 0”起步。
// FPGA 加载配置时会把每个触发器设成指定的初值，所以它在 FPGA 上能用。
// 在芯片上呢？make synth TOP=por，再 make initlog TOP=por 看综合工具怎么说。
module por (
    input  logic clk,
    output logic rst
);
    logic [3:0] cnt = 4'd0;

    always_ff @(posedge clk) begin
        if (cnt != 4'd15) cnt <= cnt + 4'd1;
    end

    assign rst = (cnt != 4'd15);
endmodule
