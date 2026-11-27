`timescale 1ns/1ps
module tb_hsreg;
    logic       clk = 1'b0;
    logic       rst, in_valid, in_ready, out_valid, out_ready;
    logic [7:0] in_data, out_data;
    logic [7:0] next_in = 8'd0, next_out = 8'd0;    // 上游按 0、1、2 … 的顺序发；下游应按同样的顺序收到
    int         sent = 0, received = 0, errors = 0, base = 0;

    hsreg #(.WIDTH(8)) dut (.*);

    always #5 clk = ~clk;

    // 每个上升沿：根据握手结果更新两边的记录
    always @(posedge clk) if (!rst) begin
        if (in_valid && in_ready) begin sent++; next_in <= next_in + 8'd1; end
        if (out_valid && out_ready) begin
            if (out_data !== next_out) begin
                if (errors < 4) $display("FAIL  %0t：收到 %0d，应为 %0d", $time, out_data, next_out);
                errors++;
            end
            received++;
            next_out <= out_data + 8'd1;
        end
    end

    initial begin
        $dumpfile("build/hsreg.vcd");
        $dumpvars(0, tb_hsreg);
        rst = 1'b1; in_valid = 1'b0; out_ready = 1'b0; in_data = 8'd0;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        // 第一段：两头随机地“有时有数据、有时堵住”
        repeat (600) begin
            @(negedge clk);
            in_valid = ($urandom % 4) != 0; in_data = next_in; out_ready = ($urandom % 3) != 0;
        end
        // 第二段：两头都畅通，数一数 100 拍能传多少个
        @(negedge clk) in_valid = 1'b1; in_data = next_in; out_ready = 1'b1;
        base = received;
        repeat (100) @(negedge clk) in_data = next_in;
        if (received - base < 99) begin
            $display("FAIL  两头都畅通时 100 拍只传了 %0d 个，应当每拍一个", received - base);
            errors++;
        end
        if (errors != 0) $fatal(1, "hsreg：%0d 处不对（已发 %0d，已收 %0d）", errors, sent, received);
        $display("PASS  hsreg：发 %0d 收 %0d，顺序一致", sent, received);
        $finish;
    end
endmodule
