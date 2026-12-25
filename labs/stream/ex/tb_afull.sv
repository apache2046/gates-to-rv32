// 路上延迟 1、3、6 个周期的三份，上游只要没看到 stop 就尽量发。查：不溢出；堵死时 16 格全用上；次序不变
`timescale 1ns/1ps
module tb_afull;
    localparam int DEPTH = 16;
    logic clk = 1'b0;
    logic rst;
    int   sp, kp;
    int   bad  [3];
    int   sent [3];
    int   got  [3];

    always #5 clk = ~clk;

    for (genvar g = 0; g < 3; g++) begin : u
        localparam int LAT = (g == 0) ? 1 : (g == 1) ? 3 : 6;
        logic           want, in_valid, stop, out_valid, out_ready;
        logic [7:0]     in_data, out_data;
        logic [LAT-1:0] road;                      // stop 走在路上

        afull #(.DEPTH(DEPTH), .LAT(LAT)) dut (.clk, .rst, .in_valid, .in_data, .stop, .out_valid, .out_ready, .out_data);

        always @(posedge clk) road <= rst ? '0 : LAT'({road, stop});
        assign in_valid = !rst && want && !road[LAT-1];          // 上游看到的是 LAT 个周期之前的 stop
        always @(negedge clk) begin
            want      <= !rst && (int'($urandom % 100) < sp);
            out_ready <= !rst && (int'($urandom % 100) < kp);
        end
        assign in_data = 8'(sent[g]);

        always @(posedge clk) begin
            if (rst) begin
                sent[g] <= 0; got[g] <= 0; bad[g] <= 0;
            end else begin
                if (in_valid) begin
                    sent[g] <= sent[g] + 1;
                    if (sent[g] - got[g] == DEPTH) begin
                        bad[g] <= bad[g] + 1;
                        if (bad[g] == 0) $display("FAIL  %0t ps，路上延迟 %0d：已经满了，又来了一个，丢了", $time, LAT);
                    end
                end
                if (out_valid && out_ready) begin
                    got[g] <= got[g] + 1;
                    if (out_data !== 8'(got[g]) && bad[g] == 0) begin
                        bad[g] <= bad[g] + 1;
                        $display("FAIL  %0t ps，路上延迟 %0d：应当收到 %h，收到 %h", $time, LAT, 8'(got[g]), out_data);
                    end
                end
            end
        end
    end

    task automatic start(input int s, input int k);
        @(negedge clk) rst = 1'b1;
        sp = s; kp = k;
        repeat (3) @(negedge clk);
        rst = 1'b0;
    endtask
    task automatic judge();
        if (bad[0] + bad[1] + bad[2] != 0) $fatal(1, "afull：喊停喊得太晚");
    endtask

    initial begin
        $dumpfile("build/afull.vcd");
        $dumpvars(0, tb_afull);
        rst = 1'b1; sp = 0; kp = 0;
        start(100, 0);                                    // 下游一直不收
        repeat (60) @(negedge clk);
        judge();
        for (int g = 0; g < 3; g++)
            if (sent[g] != DEPTH) $fatal(1, "afull：堵死的时候只用上了 %0d 格，应当是 %0d 格：喊停喊得太早", sent[g], DEPTH);
        start(100, 50); repeat (3000) @(negedge clk); judge();
        start(60, 60);  repeat (3000) @(negedge clk); judge();
        if (got[1] < 1000) $fatal(1, "afull：只收到 %0d 个，这个测试没有测到东西", got[1]);
        $display("PASS  afull：路上延迟 1、3、6 个周期都没有溢出，16 格也都用得上");
        $finish;
    end
endmodule
