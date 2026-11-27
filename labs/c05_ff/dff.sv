// D 触发器：每个时钟上升沿，把 d 此刻的值记到 q 里
module dff (
    input  logic clk,
    input  logic d,
    output logic q
);
    always_ff @(posedge clk) begin
        q <= d;
    end
endmodule
