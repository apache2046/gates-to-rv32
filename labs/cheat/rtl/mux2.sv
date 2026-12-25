// 二选一：条件为 1 取冒号前面的，为 0 取后面的
module mux2 (
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic       sel,
    output logic [7:0] y
);
    assign y = sel ? b : a;
endmodule
