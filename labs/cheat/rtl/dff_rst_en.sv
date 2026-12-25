// 带同步复位和使能的寄存器：全书最常用的形状。复位写在前，所以复位优先于使能
module dff_rst_en (
    input  logic       clk,
    input  logic       rst,
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    always_ff @(posedge clk) begin
        if (rst)     q <= '0;                   // 同步复位：只在时钟沿起作用
        else if (en) q <= d;                    // 没有 else：en 为 0 就保持原值
    end
endmodule
