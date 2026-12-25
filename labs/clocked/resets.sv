// 两种复位放在一起比：同一个 d、同一个 rst，接两只触发器
module resets (
    input  logic clk,
    input  logic rst,
    input  logic d,
    output logic q_sync,     // 同步复位：rst 只在时钟沿被看到
    output logic q_async     // 异步复位：rst 一来立刻清零，不等时钟
);
    always_ff @(posedge clk) begin
        if (rst) q_sync <= 1'b0;
        else     q_sync <= d;
    end

    always_ff @(posedge clk or posedge rst) begin
        if (rst) q_async <= 1'b0;
        else     q_async <= d;
    end
endmodule
