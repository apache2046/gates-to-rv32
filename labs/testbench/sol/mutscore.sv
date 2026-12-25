// 练习 mutscore 的参考答案：参考模型记“第几个周期”和“桶里有几个”，每个周期核对 grant 和 level；req 的疏密分段变化，途中复位几次
`timescale 1ns/1ps
module tb_bucket;
    localparam int MAX = 4, PERIOD = 5;

    logic       clk = 1'b0;
    logic       rst = 1'b1, req = 1'b0, grant;
    logic [2:0] level;

    bucket #(.MAX(MAX), .PERIOD(PERIOD)) dut (.*);

    always #5 clk = ~clk;

    int unsigned rng = 32'h2026_1225;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    // 参考模型换一种思路：不用倒着归零的计时器，直接记复位以后过了几个周期，除以 PERIOD 有没有余数
    int cycle = 0, tokens = MAX, p_req = 50;
    bit want, refill;

    initial begin
        repeat (2) @(negedge clk);
        for (int i = 0; i < 3000; i++) begin
            // 每 40 个周期换一次 req 的概率：0、33、66 或 100，两头分别把桶逼满、逼空
            if (i % 40 == 0) p_req = 100 * int'(rnd() % 4) / 3;
            rst = (i > 0) && (rnd() % 150 == 0);
            req = rnd() % 100 < p_req;
            #1;
            want = req && tokens > 0;
            if (grant !== want || int'(level) !== tokens) begin
                $display("FAIL  bucket：%0d ns，grant %b 应当是 %b，level %0d 应当是 %0d",
                         $time, grant, want, level, tokens);
                $fatal(1);
            end
            cycle++;
            refill = (cycle % PERIOD == 0) && tokens < MAX;
            tokens = tokens + int'(refill) - int'(want);
            if (rst) begin
                cycle  = 0;
                tokens = MAX;
            end
            @(negedge clk);
        end
        $display("PASS  bucket：3000 个周期，grant 和 level 每个周期都对");
        $finish(0);
    end
endmodule
