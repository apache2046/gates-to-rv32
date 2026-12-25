// 没有复位的寄存器：数据通路上常用。上电之后、第一次写入之前，它的值不确定
module dff_plain (
    input  logic       clk,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk) q <= d;
endmodule
