// 非阻塞赋值：右边读到的都是时钟沿之前的旧值
module swap (
    input  logic       clk,
    input  logic       load,
    input  logic [7:0] x,
    input  logic [7:0] y,
    output logic [7:0] a,
    output logic [7:0] b
);
    always_ff @(posedge clk) begin
        if (load) begin
            a <= x;
            b <= y;
        end else begin
            a <= b;
            b <= a;
        end
    end
endmodule
