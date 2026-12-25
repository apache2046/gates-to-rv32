// 打印变成一个只给仿真用的单元，不会占用电路。调试时可以留着
// Yosys：收下
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    always_ff @(posedge clk) begin
        y <= a;
        $display("y = %h", y);
    end
endmodule
