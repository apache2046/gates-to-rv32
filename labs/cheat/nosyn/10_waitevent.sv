// 一段代码里等两次时钟，是测试台的写法；电路里换成状态机
// Yosys：报错
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    always begin
        @(posedge clk) y <= a;
        @(posedge clk) y <= b;
    end
endmodule
