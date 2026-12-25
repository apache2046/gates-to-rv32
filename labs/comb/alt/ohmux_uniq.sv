// 独热选择器，写成 unique case：向工具保证“任何时刻恰好有一条成立”
module ohmux (
    input  logic [3:0][7:0] d,
    input  logic [3:0]      hot,
    output logic [7:0]      y
);
    always_comb begin
        y = '0;
        unique case (1'b1)
            hot[0]: y = d[0];
            hot[1]: y = d[1];
            hot[2]: y = d[2];
            hot[3]: y = d[3];
        endcase
    end
endmodule
