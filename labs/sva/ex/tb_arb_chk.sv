// 练习 arb_chk 的测试台：六个仲裁器收到同一串请求（先随机，最后四个一起来），各配一份你的检查器
`timescale 1ns/1ps
module tb_arb_chk;
    logic       clk = 1'b0, rst = 1'b1;
    logic [3:0] req = 4'd0;

    always #5 clk = ~clk;

    for (genvar v = 0; v < 6; v++) begin : dut
        logic [3:0] gnt;
        arb_dut #(.V(v)) u (.clk(clk), .rst(rst), .req(req), .gnt(gnt));
        arb_chk chk (.clk(clk), .rst(rst), .req(req), .gnt(gnt));
    end

    int unsigned rng = 32'h1357_9BDF;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    initial begin
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 3000; i++) begin
            @(negedge clk);
            for (int k = 0; k < 4; k++)
                if (rnd() % 100 < 30) req[k] = ~req[k];
        end
        // 歇两个周期，再四个一起来，举满 5 个周期；每一轮从不同的设备排起
        repeat (8) begin
            @(negedge clk) req = 4'b0000;
            @(negedge clk);
            @(negedge clk) req = 4'b1111;
            repeat (4) @(negedge clk);
        end
        $display("END");
        $finish;
    end
endmodule
