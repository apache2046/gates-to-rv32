// 两份 mac1 并排放：每个周期收两组、出两组，每一份自己一点没变
module mac_x2 (
    input  logic        clk,
    input  logic        rst,
    input  logic [1:0]  in_valid,
    input  logic [31:0] a,           // 两组拼在一起，低一半是第 0 组
    input  logic [31:0] b,
    input  logic [63:0] c,
    output logic [1:0]  out_valid,
    output logic [63:0] y
);
    for (genvar i = 0; i < 2; i++) begin : g_copy
        mac u (.clk(clk), .rst(rst), .in_valid(in_valid[i]), .a(a[16*i +: 16]), .b(b[16*i +: 16]), .c(c[32*i +: 32]),
               .out_valid(out_valid[i]), .y(y[32*i +: 32]));
    end
endmodule
