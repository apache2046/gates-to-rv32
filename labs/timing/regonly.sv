// 三级寄存器首尾相接，中间什么逻辑都没有：看光是寄存器和连线能跑多快
module regonly (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q
);
    logic [7:0] r1, r2;
    always_ff @(posedge clk) begin
        r1 <= d;
        r2 <= r1;
        q  <= r2;
    end
endmodule
