// 练习 cnt64 的测试台：64 个计数器同时跑，第 k 个从“低 k 位再加几下就全部进位”的地方开始，使能随机停
`timescale 1ns/1ps
module tb_cnt64;
    logic        clk = 1'b0, rst = 1'b1, en = 1'b0;
    logic [63:0] q [64];
    logic [63:0] want [64];
    int          bad = 0;

    always #5 clk = ~clk;

    for (genvar k = 0; k < 64; k++) begin : g
        // 高位是一串杂乱的数，低 k + 1 位全是 1，再往回退 5
        localparam logic [63:0] R = ((64'h5A3C_96E1_7B2D_48F0 | ((64'd2 << k) - 64'd1)) - 64'd5);
        cnt64 #(.RESET(R)) dut (.clk, .rst, .en, .q(q[k]));
        always_ff @(posedge clk) want[k] <= rst ? R : want[k] + 64'(en);
    end

    // 再加四个：复位值的低 16、32、48、64 位正好全是 1，复位之后的第一下就要一路进位
    logic [63:0] q2 [4], want2 [4];
    for (genvar k = 0; k < 4; k++) begin : h
        localparam logic [63:0] R = 64'h5A3C_96E1_7B2D_48F0 | (64'hFFFF_FFFF_FFFF_FFFF >> (48 - 16 * k));
        cnt64 #(.RESET(R)) dut (.clk, .rst, .en, .q(q2[k]));
        always_ff @(posedge clk) want2[k] <= rst ? R : want2[k] + 64'(en);
    end

    initial begin
        repeat (2) @(negedge clk);
        for (int n = 0; n < 400; n++) begin
            rst = (n == 200);                                     // 中途再复位一次
            en  = ($urandom % 3) != 0;
            @(negedge clk);
            for (int k = 0; k < 64; k++) begin
                if (q[k] !== want[k]) begin
                    bad++;
                    if (bad <= 3) $display("第 %0d 个周期，第 %0d 个计数器：q = %h，应当是 %h", n, k, q[k], want[k]);
                end
            end
            for (int k = 0; k < 4; k++) begin
                if (q2[k] !== want2[k]) begin
                    bad++;
                    if (bad <= 3) $display("第 %0d 个周期，复位值的低 %0d 位全是 1 的那个：q = %h，应当是 %h", n, 16 * (k + 1), q2[k], want2[k]);
                end
            end
        end
        if (bad != 0) $fatal(1, "FAIL  cnt64：%0d 次不对", bad);
        $display("PASS  cnt64：64 个起点，每个 400 个周期，逐个周期都对");
        $finish;
    end
endmodule
