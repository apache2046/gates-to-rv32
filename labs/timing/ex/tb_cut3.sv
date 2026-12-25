// cut3 的测试台：每个周期送进一组新的数，结果应当隔 4 个上升沿出来，一个不错。
// 不对的时候先看是不是只是早到或晚到了；如果不是，就举一个算错的例子
`timescale 1ns/1ps
module tb_cut3;
    logic        clk = 1'b0;
    logic [15:0] a = '0, b = '0;
    logic [31:0] p;

    cut3 dut (.clk(clk), .a(a), .b(b), .p(p));

    always #5 clk = ~clk;

    localparam int LAT = 4;
    logic [15:0] ha [8], hb [8];               // ha[k]、hb[k]：k + 1 个沿之前送进去的那一组
    logic [31:0] h [8];                        // 它们的积
    int          n = 0;
    int          bad [8];                      // 假如结果隔 k + 1 个沿出来，有几个不对
    string       example = "";

    always @(posedge clk) begin
        #1;
        for (int i = 7; i > 0; i--) begin
            h[i] = h[i-1]; ha[i] = ha[i-1]; hb[i] = hb[i-1];
        end
        h[0] = 32'(a) * 32'(b); ha[0] = a; hb[0] = b;
        n++;
        if (n > 10) begin
            if (p !== h[LAT-1] && example == "")
                example = $sformatf("%0d × %0d 应当是 %0d，得到 %0d", ha[LAT-1], hb[LAT-1], h[LAT-1], p);
            for (int k = 0; k < 8; k++) if (p !== h[k]) bad[k]++;
        end
    end

    initial begin
        for (int k = 0; k < 8; k++) bad[k] = 0;
        repeat (3000) begin
            @(negedge clk);
            a = 16'($urandom); b = 16'($urandom);
            if ($urandom % 16 == 0) a = 16'hFFFF;
            if ($urandom % 16 == 0) b = 16'hFFFF;
        end
        if (bad[LAT-1] != 0) begin
            for (int k = 0; k < 8; k++)
                if (bad[k] == 0) example = $sformatf("积都是对的，只是隔了 %0d 个上升沿出来，应当隔 %0d 个", k + 1, LAT);
            $display("FAIL  cut3：%0d 个周期里有 %0d 个不对。%s", n - 10, bad[LAT-1], example);
            $fatal(1);
        end
        $display("PASS  cut3：%0d 个周期都对，结果隔 %0d 个上升沿出来", n - 10, LAT);
        $finish;
    end
endmodule
