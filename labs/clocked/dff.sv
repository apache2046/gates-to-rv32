// D 触发器：时钟上升沿到来时把 d 存起来，放到 q 上，一直保持到下一个上升沿
module dff (
    input  logic clk,
    input  logic d,
    output logic q
);
    always_ff @(posedge clk) begin
        q <= d;
    end
endmodule
