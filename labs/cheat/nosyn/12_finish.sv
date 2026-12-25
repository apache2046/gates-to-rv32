// 停止仿真只对仿真器有意义
// Yosys：报错
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    always_ff @(posedge clk) begin
        y <= a;
        if (en) $finish;
    end
endmodule
