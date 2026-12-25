// 看 ID 起什么作用：先发一个慢的读（地址第 16 位是 1，多等 12 个周期），紧接着发一个快的读，各 4 拍。
//   平时：两个读用不同的 ID，快的先回来       +same：两个读用同一个 ID，快的只好等着
`timescale 1ns/1ps
module tb_axi_order;
    logic clk = 1'b0, rst = 1'b1;
    always #5 clk = ~clk;

    logic        arvalid = 1'b0, arready, rvalid, rready = 1'b1, rlast;
    logic [1:0]  arid = 2'd0, rid, rresp;
    logic [31:0] araddr = 32'd0, rdata;
    logic        awready, wready, bvalid;
    logic [1:0]  bid, bresp;
    axi_mem #(.WORDS(64), .LAT(4), .SLOW(12)) mem (
        .*, .awvalid(1'b0), .awid(2'd0), .awaddr(32'd0), .awlen(8'd0), .awsize(3'd0), .awburst(2'd0),
        .wvalid(1'b0), .wdata(32'd0), .wstrb(4'd0), .wlast(1'b0), .bready(1'b1), .arlen(8'd3), .arsize(3'd2), .arburst(2'b01)
    );
    axi_watch watch (
        .*, .awvalid(1'b0), .awid(2'd0), .awaddr(32'd0), .awlen(8'd0), .awsize(3'd0), .awburst(2'd0),
        .wvalid(1'b0), .wdata(32'd0), .wstrb(4'd0), .wlast(1'b0), .bready(1'b1), .arlen(8'd3), .arsize(3'd2), .arburst(2'b01)
    );

    int cyc = 0, t0, t_fast = 0, t_slow = 0, n = 0;
    always @(posedge clk) begin
        cyc <= cyc + 1;
        if (rvalid && rready && rlast) begin
            if (rdata[7:4] == 4'hb) t_fast = cyc - t0; else t_slow = cyc - t0;
            n = n + 1;
        end
    end

    task automatic ask(input logic [1:0] id, input logic [31:0] a);
        arvalid = 1'b1; arid = id; araddr = a;
        do @(posedge clk); while (!arready);
        @(negedge clk) arvalid = 1'b0;
    endtask

    logic same;
    initial begin
        same = $test$plusargs("same");
        $dumpfile("build/axi_order.vcd");
        $dumpvars(0, tb_axi_order);
        for (int i = 0; i < 4; i++) begin mem.mem[i] = 32'ha0 + i; mem.mem[4 + i] = 32'hb0 + i; end
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        t0 = cyc;
        ask(2'd1, 32'h0001_0000);                          // 慢的，数据是 a0 – a3
        ask(same ? 2'd1 : 2'd2, 32'h0000_0010);            // 快的，数据是 b0 – b3
        while (n < 2) @(negedge clk);
        repeat (2) @(negedge clk);
        if (same) $display("同一个 ID：快的那次第 %0d 个周期收完，慢的那次第 %0d 个", t_fast, t_slow);
        else      $display("两个 ID：  快的那次第 %0d 个周期收完，慢的那次第 %0d 个", t_fast, t_slow);
        if (same != (t_slow < t_fast)) $fatal(1, "FAIL  axi_order：返回的次序不对");
        $display("PASS  axi_order");
        $finish;
    end
    initial begin
        #2000;
        $fatal(1, "FAIL  axi_order：等太久了");
    end
endmodule
