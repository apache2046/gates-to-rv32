// 两种首尾相接的 4 位移位寄存器
module rings (
    input  logic       clk,
    input  logic       rst,
    output logic [3:0] ring,       // 环形计数器：一个 1 转圈，4 个状态
    output logic [3:0] john        // Johnson 计数器：接回来之前取反，8 个状态
);
    always_ff @(posedge clk) begin
        if (rst) begin
            ring <= 4'b0001;       // 复位值必须有一个 1：全 0 转多少圈都是全 0
            john <= 4'b0000;
        end else begin
            ring <= {ring[2:0],  ring[3]};
            john <= {john[2:0], ~john[3]};
        end
    end
endmodule
