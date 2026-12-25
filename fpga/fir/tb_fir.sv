// 三种接法共用的测试台。输入和应当的输出都由 model.py 算好，一位也不许差；延迟由测试台自己量。
// 同一段输入放两遍，中间只复位三个周期：里面留着的旧样本有没有清掉，只有第二遍的开头看得出来
`timescale 1ns/1ps
`ifndef DUT
`define DUT fir_direct
`endif
module tb_fir;
    localparam int N = 740;                                 // 和 model.py 造的一样多
    localparam logic signed [15:0] JUNK = 16'sd12345;
    logic               clk = 1'b0, rst = 1'b1;
    logic signed [15:0] x = 16'sd0, y;
    logic [15:0]        xs [N], ys [N];
    int                 lat = 0, n, file = 0;
    string              dir, name;
    `DUT dut (.*);
    always #5 clk = ~clk;

    initial begin
        if (!$value$plusargs("dir=%s", dir)) dir = "build";
        $readmemh({dir, "/x.hex"}, xs);
        $readmemh({dir, "/y.hex"}, ys);
        if ($value$plusargs("wave=%s", name)) file = $fopen(name, "w");
        for (int pass = 1; pass <= 2; pass++) begin
            rst = 1'b1;
            x   = JUNK;                                     // 复位的时候送来的不算数
            repeat (3) @(negedge clk);
            rst = 1'b0;
            for (int i = 0; i < N + 40; i++) begin
                x = (i < N) ? xs[i] : JUNK;                 // 第一遍结束的时候，里面装满了和第二遍无关的东西
                @(negedge clk);
                if (file != 0 && pass == 1) $fdisplay(file, "%0d %0d", x, y);
                if (lat == 0 && y > 0) lat = i + 1;         // 第一个样本是脉冲，它的输出一定大于 0
                n = i + 1 - lat;                            // 现在出来的，是第几个样本的结果
                if (lat != 0 && n >= 0 && n < N && y !== ys[n]) begin
                    $display("FAIL  第 %0d 遍的第 %0d 个输出是 %0d，应当是 %0d", pass, n, y, $signed(ys[n]));
                    $fatal(1);
                end
                if (lat == 0 && i == 39) begin
                    $display("FAIL  四十个周期过去了，还没有输出（y = %b）", y);
                    $fatal(1);
                end
            end
        end
        $display("PASS  两遍，每遍 %0d 个输出，和 Python 逐位相同；延迟 %0d 个周期", N, lat);
        $finish;
    end
endmodule
