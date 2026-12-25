// RGB 转灰度：y = (77 r + 150 g + 29 b + 128) / 256，三级流水，两个标志陪着数据一起走
module valid3 (
    input  logic       clk,
    input  logic       rst,
    input  logic       in_valid,
    input  logic       in_last,
    input  logic [7:0] r,
    input  logic [7:0] g,
    input  logic [7:0] b,
    output logic       out_valid,
    output logic       out_last,
    output logic [7:0] y
);
    logic [15:0] pr, pg, pb;
    logic [15:0] s;

    always_ff @(posedge clk) begin
        pr <= 16'(r) * 16'd77;
        pg <= 16'(g) * 16'd150;
        pb <= 16'(b) * 16'd29;
        s  <= pr + pg + pb;
        y  <= 8'((s + 16'd128) >> 8);
    end

    // 数据走三级，标志也走三级：两个三位的移位寄存器
    logic [2:0] v, l;
    always_ff @(posedge clk) begin
        if (rst) v <= '0;                    // valid 说了算，必须复位；路上的像素随之作废
        else     v <= {v[1:0], in_valid};
    end
    always_ff @(posedge clk) l <= {l[1:0], in_last};     // valid 为 0 时没人看 last，可以不复位

    assign out_valid = v[2];
    assign out_last  = l[2];
endmodule
