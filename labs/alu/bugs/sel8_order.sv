// 八选一的两种接法，数据都是 32 位。综合的时候各当一个顶层来量，仿真的时候一起测

// 编码选择：sel 是一个编号，0 到 7
module sel8_code (
    input  logic [7:0][31:0] d,
    input  logic [2:0]       sel,
    output logic [31:0]      y
);
    assign y = d[sel];
endmodule

// 独热选择：hot 的 8 根线里恰好有一根是 1，它就直接是“这一路放不放行”
module sel8_hot (
    input  logic [7:0][31:0] d,
    input  logic [7:0]       hot,
    output logic [31:0]      y
);
    for (genvar b = 0; b < 32; b++) begin : g_bit
        logic [7:0] column;                                 // 8 路数据的第 b 位
        for (genvar k = 0; k < 8; k++) begin : g_way
            assign column[k] = d[7 - k][b];
        end
        assign y[b] = |(column & hot);
    end
endmodule

module sel8 (
    input  logic [7:0][31:0] d,
    input  logic [2:0]       sel,
    output logic [31:0]      y_code,
    output logic [31:0]      y_hot
);
    sel8_code u_code (.d(d), .sel(sel), .y(y_code));
    sel8_hot  u_hot  (.d(d), .hot(8'd1 << sel), .y(y_hot));
endmodule
