// sdpram 的测试台：随机读写，地址故意挤在一小块里，好让读和写经常撞上。
// 每个周期看两眼 rdata：时钟沿之后一眼，下一个沿之前（读地址已经换了）再看一眼。异步读过不了第二眼
`timescale 1ns/1ps
module tb_sdpram;
    localparam int W = 8, D = 256;

    logic                 clk = 1'b0, we = 1'b0, re = 1'b0;
    logic [$clog2(D)-1:0] waddr = '0, raddr = '0;
    logic [W-1:0]         wdata = '0, rdata;
    int                   errors = 0, hits = 0, reads = 0;

    sdpram #(.W(W), .D(D)) dut (.*);

    always #5 clk = ~clk;

    logic [W-1:0] model [D];             // 参考模型：先写后读，就是写优先
    bit           known [D];             // 写过的单元才核对
    logic [W-1:0] want = '0;
    bit           want_known = 1'b0;

    task automatic look(input string when_);
        if (want_known && rdata !== want) begin
            if (errors < 4) $display("  %0t ns（%s）：rdata = %h，应当是 %h", $time, when_, rdata, want);
            errors++;
        end
    endtask

    always @(posedge clk) begin
        if (we) begin
            model[waddr] = wdata;
            known[waddr] = 1'b1;
        end
        if (re) begin
            want = model[raddr];
            want_known = known[raddr];
            reads++;
            if (we && waddr == raddr) hits++;
        end
        #1 look("时钟沿之后");
        #8 look("下一个沿之前");
    end

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/sdpram.vcd");
        $dumpvars(0, tb_sdpram);
        for (int i = 0; i < 6000; i++) begin
            @(negedge clk);
            we    <= ($urandom_range(99) < 60);
            re    <= ($urandom_range(99) < 70);
            waddr <= (i / 1000) % 2 ? 8'($urandom) : 8'($urandom_range(7));
            raddr <= (i / 1000) % 2 ? 8'($urandom) : 8'($urandom_range(7));
            wdata <= 8'($urandom);
        end
        @(negedge clk);
        if (errors != 0) begin
            $display("FAIL  sdpram：%0d 次读出不对", errors);
            $fatal(1);
        end
        $display("PASS  sdpram：读了 %0d 次，其中 %0d 次和写撞在同一个单元", reads, hits);
        $finish;
    end
endmodule
