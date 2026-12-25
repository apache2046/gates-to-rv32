// 给网页画波形用：上游一直有数据，下游停两拍，看 skid 怎样把来不及挡住的那一个收进备用格
`timescale 1ns/1ps
module wave_skid;
    logic clk = 1'b0;
    always #5 clk = ~clk;
    logic       rst = 1'b1, in_valid = 1'b0, in_ready, out_valid, out_ready = 1'b1;
    logic [7:0] in_data = 8'd0, out_data;
    skid dut (.clk, .rst, .in_valid, .in_ready, .in_data, .out_valid, .out_ready, .out_data);

    always @(posedge clk)                               // 被收下才换下一个
        if (!rst && in_valid && in_ready) in_data <= #1 in_data + 8'd1;

    initial begin
        repeat (2) @(negedge clk);
        rst = 1'b0; in_valid = 1'b1; in_data = 8'd1;
        $dumpfile("build/wave_skid.vcd");
        $dumpvars(0, wave_skid);
        repeat (3) @(negedge clk);
        out_ready = 1'b0;
        repeat (2) @(negedge clk);
        out_ready = 1'b1;
        repeat (5) @(negedge clk);
        $finish;
    end
endmodule
