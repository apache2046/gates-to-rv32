// addtree 的测试台：每个周期送进八个新的数，和应当隔 4 个上升沿出来。
// 不对的时候先看是不是只是早到或晚到了；如果不是，就举一个算错的例子
`timescale 1ns/1ps
module tb_addtree;
    logic         clk = 1'b0;
    logic [127:0] x = '0;
    logic [18:0]  sum;

    addtree dut (.clk(clk), .x(x), .sum(sum));

    always #5 clk = ~clk;

    function automatic logic [18:0] total(input logic [127:0] v);
        int t;
        t = 0;
        for (int i = 0; i < 8; i++) t += int'(v[16*i +: 16]);
        total = 19'(t);
    endfunction

    localparam int LAT = 4;
    logic [127:0] hx [8];                      // hx[k]：k + 1 个沿之前送进去的那一组
    logic [18:0]  h [8];                       // 它的和
    int           n = 0;
    int           bad [8];                     // 假如结果隔 k + 1 个沿出来，有几个不对
    string        example = "";

    always @(posedge clk) begin
        #1;
        for (int i = 7; i > 0; i--) begin
            h[i] = h[i-1]; hx[i] = hx[i-1];
        end
        h[0] = total(x); hx[0] = x;
        n++;
        if (n > 10) begin
            if (sum !== h[LAT-1] && example == "")
                example = $sformatf("输入 %h 时，和应当是 %0d，得到 %0d", hx[LAT-1], h[LAT-1], sum);
            for (int k = 0; k < 8; k++) if (sum !== h[k]) bad[k]++;
        end
    end

    initial begin
        for (int k = 0; k < 8; k++) bad[k] = 0;
        repeat (3000) begin
            @(negedge clk);
            x = {$urandom, $urandom, $urandom, $urandom};
            if ($urandom % 8 == 0) x = '1;     // 八个都是最大值：和要 19 位才放得下
        end
        if (bad[LAT-1] != 0) begin
            for (int k = 0; k < 8; k++)
                if (bad[k] == 0) example = $sformatf("和都是对的，只是隔了 %0d 个上升沿出来，应当隔 %0d 个", k + 1, LAT);
            $display("FAIL  addtree：%0d 个周期里有 %0d 个不对。%s", n - 10, bad[LAT-1], example);
            $fatal(1);
        end
        $display("PASS  addtree：%0d 个周期都对，结果隔 %0d 个上升沿出来", n - 10, LAT);
        $finish;
    end
endmodule
