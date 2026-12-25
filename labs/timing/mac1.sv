// y = a * b + c，不切：输入寄存器和输出寄存器之间是一整个乘法加一次加法
module mac (
    input  logic        clk,
    input  logic        rst,
    input  logic        in_valid,
    input  logic [15:0] a,
    input  logic [15:0] b,
    input  logic [31:0] c,
    output logic        out_valid,
    output logic [31:0] y
);
    logic        v1;
    logic [15:0] a1, b1;
    logic [31:0] c1;

    always_ff @(posedge clk) begin           // 有效标志要复位，数据不用
        if (rst) {v1, out_valid} <= '0;
        else     {v1, out_valid} <= {in_valid, v1};
    end

    always_ff @(posedge clk) begin
        a1 <= a;
        b1 <= b;
        c1 <= c;
        y  <= a1 * b1 + c1;
    end
endmodule
