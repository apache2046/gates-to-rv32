// 给网页画波形用：外部复位在任意时刻来、任意时刻走，rst_sync 送出的 rst 立刻生效、对齐撤销
`timescale 1ns/1ps
module wave_rst;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    logic arst = 1'b0, rst;
    rst_sync dut (.clk, .arst, .rst);

    initial begin
        repeat (3) @(negedge clk);
        $dumpfile("build/wave_rst.vcd");
        $dumpvars(0, wave_rst);
        #13   arst = 1'b1;
        #18.5 arst = 1'b0;
        #50   $finish;
    end
endmodule
