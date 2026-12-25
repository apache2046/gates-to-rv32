// 名额从 1 个到 14 个，路上 1、2、4 级寄存器：每 1000 个周期各能过几个
`timescale 1ns/1ps
module tb_credits;
    logic clk = 1'b0;
    logic rst;
    int   got [3][15];

    always #5 clk = ~clk;

    for (genvar l = 0; l < 3; l++) begin : g_lat
        for (genvar c = 1; c <= 14; c++) begin : g_cr
            logic       in_ready, out_valid;
            logic [7:0] in_data, out_data, want;
            credit_link #(.WIDTH(8), .CREDITS(c), .LAT(1 << l)) dut (.clk, .rst, .in_valid(1'b1), .in_ready, .in_data, .out_valid, .out_ready(1'b1), .out_data);
            always @(posedge clk) begin
                if (rst) begin
                    in_data <= '0; want <= '0; got[l][c] <= 0;
                end else begin
                    if (in_ready) in_data <= in_data + 1'b1;
                    if (out_valid) begin
                        if (out_data !== want) $fatal(1, "名额 %0d、路上 %0d 级：应当是 %h，收到 %h", c, 1 << l, want, out_data);
                        want <= want + 1'b1;
                        got[l][c] <= got[l][c] + 1;
                    end
                end
            end
        end
    end

    initial begin
        rst = 1'b1;
        repeat (3) @(negedge clk);
        rst = 1'b0;
        repeat (100) @(negedge clk);               // 先跑稳
        for (int l = 0; l < 3; l++) for (int c = 1; c <= 14; c++) got[l][c] = 0;
        repeat (1000) @(negedge clk);
        $display("名额      1    2    3    4    5    6    7    8    9   10   11   12   13   14");
        for (int l = 0; l < 3; l++) begin
            $write("路上 %0d 级", 1 << l);
            for (int c = 1; c <= 14; c++) $write(" %4d", got[l][c]);
            $write("\n");
        end
        $display("PASS  credits：每 1000 个周期过几个");
        $finish;
    end
endmodule
