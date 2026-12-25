// 发 500 个字节，接收方随机停顿。+ready=100：接收方从不停顿；+bad：发送方等待时偶尔会换数据
`timescale 1ns/1ps
module tb_vacuous;
    logic       clk = 1'b0, rst = 1'b1, valid = 1'b0, ready = 1'b0, bad = 1'b0;
    logic [7:0] data = 8'h00;
    int         p_ready = 60, sent = 0;

    vacuous props (.*);

    always #5 clk = ~clk;

    int unsigned rng = 32'h0BAD_CAFE;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    logic taken = 1'b0;                       // 上一个沿上被收下了
    always @(posedge clk) taken <= valid && ready;

    initial begin
        void'($value$plusargs("ready=%d", p_ready));
        bad = $test$plusargs("bad");
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        while (sent < 500) begin
            @(negedge clk);
            if (taken) begin sent++; valid = 1'b0; end
            if (!valid && rnd() % 100 < 70) begin valid = 1'b1; data = 8'(rnd()); end
            else if (valid && bad && rnd() % 100 < 10) data = ~data;
            ready = (rnd() % 100 < p_ready);
        end
        $display("PASS  vacuous：500 个字节都送到了");
        $finish;
    end
endmodule
