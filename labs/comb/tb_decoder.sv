// decoder 的测试台：同一份代码，例化成 4 位、8 位和 32 位三种，全部穷举
`timescale 1ns/1ps
module tb_decoder;
    logic        en;
    logic [4:0]  sel;
    logic [3:0]  y4;
    logic [7:0]  y8;
    logic [31:0] y32;

    decoder #(.N(4))  d4  (.en(en), .sel(sel[1:0]), .y(y4));
    decoder           d8  (.en(en), .sel(sel[2:0]), .y(y8));     // 不写参数就用默认的 8
    decoder #(.N(32)) d32 (.en(en), .sel(sel),      .y(y32));

    initial begin
        for (int i = 0; i < 64; i++) begin
            {en, sel} = i[5:0];
            #1;
            if (y4 !== (en ? 4'd1 << sel[1:0] : 4'd0) || y8 !== (en ? 8'd1 << sel[2:0] : 8'd0)
                || y32 !== (en ? 32'd1 << sel : 32'd0)) begin
                $display("FAIL  decoder：en=%b sel=%0d 时 y4=%b y8=%b y32=%h", en, sel, y4, y8, y32);
                $fatal(1);
            end
        end
        $display("PASS  decoder：4 位、8 位、32 位三种宽度都对");
        $finish;
    end
endmodule
