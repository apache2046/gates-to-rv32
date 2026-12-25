// 不停地给密码锁随机的字节，看多久能碰开。+n= 是试多少个周期；+k= 直接给出四个字节去开锁
`timescale 1ns/1ps
module tb_lock;
    logic        clk = 1'b0, rst = 1'b1, open;
    logic [7:0]  key = 8'h00;
    logic [31:0] code;
    int          n = 1000000, tried = 0;

    lock dut (.*);

    always #5 clk = ~clk;

    int unsigned rng = 32'h3141_5926;
    function automatic int unsigned rnd();
        rng ^= rng << 13;
        rng ^= rng >> 17;
        rng ^= rng << 5;
        return rng;
    endfunction

    initial begin
        void'($value$plusargs("n=%d", n));
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        if ($value$plusargs("k=%h", code)) begin
            for (int i = 3; i >= 0; i--) begin key = code[8 * i +: 8]; @(negedge clk); end
            if (open) $display("PASS  lock：%h 打开了锁", code);
            else      $fatal(1, "FAIL  lock：%h 打不开", code);
        end else begin
            while (!open && tried < n) begin key = 8'(rnd()); tried++; @(negedge clk); end
            if (open) $display("随机试了 %0d 个字节，碰开了", tried);
            else      $display("随机试了 %0d 个字节，锁还是关着的", tried);
        end
        $finish;
    end
endmodule
