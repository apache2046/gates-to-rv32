// 上电初值写在声明里：FPGA 的触发器一配置好就是这个值，不用等复位。两个模块只差初值是 0 还是 1
module powerup_zeros (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    logic [7:0] r = 8'h00;
    always_ff @(posedge clk) if (en) r <= d;
    assign q = r;
endmodule

module powerup_ones (
    input  logic       clk,
    input  logic       en,
    input  logic [7:0] d,
    output logic [7:0] q
);
    logic [7:0] r = 8'hFF;
    always_ff @(posedge clk) if (en) r <= d;
    assign q = r;
endmodule
