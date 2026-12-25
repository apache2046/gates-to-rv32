// 两种读法并排看：写进去的一样，读的时刻也一样。fifo 的数据先摆好等你取；fifo_std 要先开口，下个周期才给
`timescale 1ns/1ps
module tb_fifo_std;
    logic       clk = 1'b0;
    logic       rst, wr, rd, rd_q;
    logic [7:0] din;
    logic       full, empty;                      // 普通读法
    logic [7:0] dout;
    logic       in_ready, out_valid;              // valid / ready
    logic [7:0] out_data;
    logic [7:0] q [$];                            // 参考模型：一个队列
    logic [7:0] want;
    int         reads = 0;

    fifo_std #(.WIDTH(8), .DEPTH(16)) dut (.clk, .rst, .wr_en(wr), .din, .full, .rd_en(rd), .dout, .empty);
    fifo     #(.WIDTH(8), .DEPTH(16)) ref_hs (.clk, .rst, .in_valid(wr), .in_ready, .in_data(din), .out_valid, .out_ready(rd), .out_data);

    always #5 clk = ~clk;

    // 上升沿上读成了，就把应当得到的数记下来；下个周期去看 dout
    always @(posedge clk) begin
        rd_q <= !rst && rd && !empty;
        if (!rst && rd && !empty) begin
            want = q.pop_front();
            if (out_data !== want) $fatal(1, "%0t ps：fifo 的队首是 %h，应当是 %h", $time, out_data, want);
        end
        if (!rst && wr && !full) q.push_back(din);
    end
    always @(negedge clk) begin
        if (rd_q) begin
            reads++;
            if (dout !== want) $fatal(1, "%0t ps：dout 是 %h，应当是 %h", $time, dout, want);
        end
    end

    task automatic cyc(input logic w, input logic [7:0] d, input logic r);
        wr = w; din = d; rd = r;
        @(negedge clk);
    endtask

    initial begin
        $dumpfile("build/fifo_std.vcd");
        $dumpvars(0, tb_fifo_std);
        rst = 1'b1; wr = 1'b0; rd = 1'b0; din = 8'h00;
        repeat (2) @(negedge clk);
        rst = 1'b0;
        cyc(1, 8'hA1, 0);
        cyc(1, 8'hA2, 0);
        cyc(1, 8'hA3, 0);
        cyc(0, 8'h00, 0);
        cyc(0, 8'h00, 1);
        cyc(0, 8'h00, 1);
        cyc(0, 8'h00, 0);
        cyc(0, 8'h00, 1);
        cyc(0, 8'h00, 0);
        repeat (3000) cyc(1'($urandom), 8'($urandom), 1'($urandom));
        if (reads < 1000) $fatal(1, "只读成了 %0d 次，这个测试没有测到东西", reads);
        $display("PASS  fifo_std：读成 %0d 次，都和参考队列一致", reads);
        $finish;
    end
endmodule
