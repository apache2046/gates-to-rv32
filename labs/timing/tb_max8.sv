// max8 的测试台，四种写法都能用：每个周期送进八个新的数，输出应当是它们里最大的那个，
// 只是晚几个周期。晚 2 个还是 3 个由设计决定，测试台自己认出来，但必须从头到尾一致
`timescale 1ns/1ps
module tb_max8;
    logic        clk = 1'b0;
    logic [63:0] x = '0;
    logic [7:0]  y;

    max8 dut (.clk(clk), .x(x), .y(y));

    always #5 clk = ~clk;

    function automatic logic [7:0] biggest(input logic [63:0] v);
        logic [7:0] m;
        m = 8'd0;
        for (int i = 0; i < 8; i++) if (v[8*i +: 8] > m) m = v[8*i +: 8];
        return m;
    endfunction

    logic [7:0] want [4];
    int n = 0, bad2 = 0, bad3 = 0;
    always @(posedge clk) begin
        #1;
        want[3] = want[2]; want[2] = want[1]; want[1] = want[0]; want[0] = biggest(x);
        n++;
        if (n > 4) begin
            if (y !== want[1]) bad2++;
            if (y !== want[2]) bad3++;
        end
    end

    initial begin
        repeat (3000) begin
            @(negedge clk);
            x = {$urandom, $urandom};
            if ($urandom % 8 == 0) x[7:0]   = 8'hFF;      // 让最大的数常常在两头
            if ($urandom % 8 == 0) x[63:56] = 8'hFF;
        end
        if (bad2 != 0 && bad3 != 0) begin
            $display("FAIL  max8：按晚 2 个周期算有 %0d 个不对，按晚 3 个算有 %0d 个不对", bad2, bad3);
            $fatal(1);
        end
        $display("PASS  max8：3000 组都对，latency %0d 个周期", bad2 == 0 ? 2 : 3);
        $finish;
    end
endmodule
