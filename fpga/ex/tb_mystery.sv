// 两种 iCE40 单元的仿真模型，只写了这里用得到的
module SB_LUT4 #(parameter [15:0] LUT_INIT = 16'd0) (output O, input I0, I1, I2, I3);
    assign O = LUT_INIT[{I3, I2, I1, I0}];
endmodule
module SB_DFFSR (output reg Q, input C, D, R);
    always @(posedge C) Q <= R ? 1'b0 : D;
endmodule

module tb_mystery;
    logic       clk = 1'b0, rst = 1'b1;
    logic [3:0] mine, chip;
    int         bad = 0;
    mystery     dut (.clk, .rst, .q(mine));
    mystery_net net (.clk, .rst, .q(chip));
    always #5 clk = ~clk;
    initial begin
        for (int i = 0; i < 2000; i++) begin
            @(negedge clk);
            if (i > 1 && mine !== chip) begin
                bad++;
                if (bad == 1) $display("第 %0d 个周期第一次不一样：芯片里是 %b，你的是 %b", i, chip, mine);
            end
            rst = (i < 2) || ($urandom_range(50) == 0);
        end
        if (bad == 0) $display("PASS  2000 个周期，中途复位几十次，和网表处处相同");
        else          $display("FAIL  2000 个周期里有 %0d 个不一样", bad);
        $finish;
    end
endmodule
