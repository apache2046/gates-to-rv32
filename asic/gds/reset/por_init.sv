// FPGA 上常见的上电复位：不用引脚，靠计数器的初值是 0，数满 15 个周期才放开。
module por (
    input  logic clk,
    output logic rst
);
    logic [3:0] cnt = 4'd0;         // 这个 0 是 FPGA 下载配置的时候写进触发器的

    always_ff @(posedge clk)
        if (cnt != 4'd15) cnt <= cnt + 4'd1;

    assign rst = cnt != 4'd15;
endmodule
