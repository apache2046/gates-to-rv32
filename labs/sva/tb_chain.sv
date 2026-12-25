// 四个发送方各发一串带编号的数据，接收方随机停顿。scoreboard 只管一件事：每一路的编号必须按次序到齐。
`timescale 1ns/1ps
module tb_chain;
    localparam int N = 4;
    logic              clk = 1'b0, rst = 1'b1, out_valid, out_ready = 1'b0;
    logic [N-1:0]      in_valid = '0, in_ready;
    logic [N-1:0][7:0] in_data = '0;
    logic [7:0]        out_data;

    chain #(.N(N), .WIDTH(8)) dut (.*);

    always #5 clk = ~clk;

    int unsigned rng = 32'h2468_ACE1;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    logic [5:0] send_no [N], want_no [N];         // 每一路下一个要发、要收的编号
    int         got = 0, errors = 0;
    initial for (int i = 0; i < N; i++) begin send_no[i] = 0; want_no[i] = 0; end

    // 沿上记账，下降沿再改输入：发送方守规矩，没被收下就一直举着
    logic [N-1:0] taken = '0;
    always @(posedge clk) begin
        taken <= in_valid & in_ready;
        if (!rst && out_valid && out_ready) begin
            got++;
            if (out_data[5:0] !== want_no[out_data[7:6]] && errors == 0) begin
                $display("FAIL  chain：%0d ns，第 %0d 路收到编号 %0d，应当是 %0d", $time, out_data[7:6], out_data[5:0], want_no[out_data[7:6]]);
                errors++;
            end
            want_no[out_data[7:6]] <= want_no[out_data[7:6]] + 6'd1;
        end
    end

    initial begin
        if ($test$plusargs("wave")) begin
            $dumpfile("build/chain.vcd");
            $dumpvars(0, tb_chain);
        end
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        for (int i = 0; i < 3000; i++) begin
            @(negedge clk);
            for (int k = 0; k < N; k++) begin
                if (taken[k]) begin in_valid[k] = 1'b0; send_no[k] = send_no[k] + 6'd1; end
                if (!in_valid[k] && rnd() % 100 < 20) begin
                    in_valid[k] = 1'b1;
                    in_data[k]  = {2'(k), send_no[k]};
                end
            end
            out_ready = (rnd() % 100 < 70);
        end
        if (errors != 0) $fatal(1, "chain：次序不对");
        $display("PASS  chain：收到 %0d 个，每一路的次序都对", got);
        $finish;
    end
endmodule
