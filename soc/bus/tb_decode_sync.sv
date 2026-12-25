// decode_sync 的测试台：像流水线那样用它，每个周期换一个地址，上一个地址的数据在下个沿上收走。
// 地址在 RAM 和 LED 之间来回跳，选择信号没有陪着数据走的错误就藏不住
`timescale 1ns/1ps
module tb_decode_sync;
    logic        clk = 1'b0, rst = 1'b1, bad;
    logic [31:0] addr = 32'd0, wdata = 32'd0, rdata;
    logic [3:0]  wstrb = 4'd0;
    logic [7:0]  led;
    always #5 clk = ~clk;
    decode_sync dut (.*);

    localparam int N = 6;
    logic [31:0] seq  [0:N-1] = '{32'h0000_0000, 32'h1000_0000, 32'h0000_0004, 32'h0000_0008, 32'h7000_0000, 32'h1000_0000};
    logic [31:0] want [0:N-1] = '{32'h0000_00a0, 32'h0000_005c, 32'h0000_00a1, 32'h0000_00a2, 32'h0000_0000, 32'h0000_005c};

    initial begin
        $dumpfile("build/decode_sync.vcd");
        $dumpvars(0, tb_decode_sync);
        for (int i = 0; i < 4; i++) dut.mem[i] = 32'ha0 + i;
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0; addr = 32'h1000_0000; wdata = 32'h5c; wstrb = 4'h1;
        @(negedge clk) wstrb = 4'h0;
        for (int i = 0; i <= N; i++) begin
            addr = (i < N) ? seq[i] : 32'd0;
            @(posedge clk);                        // 这个沿上：收走上一个地址的数据，同时送进这一个地址
            if (i > 0 && rdata !== want[i-1])
                $fatal(1, "FAIL  %0d ns，地址 0x%h 的数据应当是 %h，收到的是 %h", $time, seq[i-1], want[i-1], rdata);
            if (i > 0 && bad !== (seq[i-1] == 32'h7000_0000)) $fatal(1, "FAIL  地址 0x%h 的 bad = %b", seq[i-1], bad);
            @(negedge clk);
        end
        $display("PASS  decode_sync：每个周期一个地址，数据都在下个周期到齐");
        $finish;
    end
endmodule
