// 乱序返回的 scoreboard：不排队，按 id 存。收到回答，拿 id 去查当初问的是什么
`timescale 1ns/1ps
module tb_ooo;
    logic       clk = 1'b0, rst = 1'b1;
    logic       req_valid = 1'b0, req_ready, rsp_valid;
    logic [1:0] req_id = 2'd0, rsp_id;
    logic [7:0] req_data = 8'd0, rsp_data;
    ooo dut (.*);
    always #5 clk = ~clk;

    always @(posedge clk) begin                         // 激励：id 和数据都随机
        if (rst) req_valid <= 1'b0;
        else if (!req_valid || req_ready) begin
            req_valid <= $urandom_range(3) != 0;
            req_id    <= 2'($urandom);
            req_data  <= 8'($urandom);
        end
    end

    // ── scoreboard：每个 id 一格 ──
    logic [3:0] waiting = 4'd0;                         // 这个 id 有没有问过、还没回答
    logic [7:0] want [4];
    int         asked = 0, oldest [4];
    int         n = 0, late = 0, errors = 0;
    always @(posedge clk) if (!rst) begin
        if (rsp_valid) begin
            n++;
            if (!waiting[rsp_id])                errors++;      // 没有问过，或者答了两遍
            else if (rsp_data !== want[rsp_id])  errors++;
            for (int i = 0; i < 4; i++)                         // 还有更早的在等，说明真的乱序了
                if (waiting[i] && oldest[i] < oldest[rsp_id]) begin late++; break; end
            waiting[rsp_id] = 1'b0;
        end
        if (req_valid && req_ready) begin
            if (waiting[req_id]) errors++;                      // 上一个还没回答，不该收下
            waiting[req_id] = 1'b1;
            want[req_id]    = 8'(req_data * req_data);
            oldest[req_id]  = asked++;
        end
    end

    initial begin
        repeat (2) @(posedge clk);
        rst <= 1'b0;
        repeat (3000) @(posedge clk);
        force req_valid = 1'b0;                                 // 不再提问，等剩下的都回答完
        repeat (20) @(posedge clk);
        $display("回答 %0d 次，其中 %0d 次插在更早的前面", n, late);
        if (errors > 0 || n == 0 || late == 0 || waiting != 4'd0)
            $fatal(1, "FAIL  tb_ooo：%0d 处不对，还欠 %b", errors, waiting);
        $display("PASS  tb_ooo");
        $finish(0);
    end
endmodule
