// 危险：Yosys 不认识 $urandom，把它当成一根没有声明、也没有人驱动的 1 位线
// Yosys：警告
module t (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y
);
    always_ff @(posedge clk) y <= 8'($urandom);
endmodule
