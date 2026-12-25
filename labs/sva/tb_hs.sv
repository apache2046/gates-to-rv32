// 一个接口，一个会故意犯规的发送方（或接收方）：看断言说不说得出是哪一条规矩被违反了。
//   +bad=none    守规矩              +bad=hold    等到一半把 valid 放下
//   +bad=data    等到一半改了数据    +bad=reset   复位期间就举起 valid
//   +bad=wait    接收方一直不收      +bad=x       ready 没有人驱动，是 x
`timescale 1ns/1ps
module tb_hs;
    logic       clk = 1'b0, rst = 1'b1, valid = 1'b0, ready = 1'b0;
    logic [7:0] data = 8'h00;
    string      bad  = "none";

`ifdef SVA
    hs_sva props (.*);                                    // 并发断言写的两条
`else
    hs_checker #(.WIDTH(8), .MAX_WAIT(6)) chk (.*);       // 完整的检查器
`endif

    always #5 clk = ~clk;

    // 送一个字节：举起 valid，对方过 wait_cycles 个周期才给 ready
    task automatic send(input logic [7:0] b, input int wait_cycles);
        @(negedge clk);
        valid = 1'b1; data = b; ready = 1'b0;
        for (int k = 0; k < wait_cycles; k++) begin
            @(negedge clk);
            if (k == 0 && bad == "hold") valid = 1'b0;    // 没被收下就放下了
            if (k == 0 && bad == "data") data  = ~b;      // 没被收下就换了数据
        end
        valid = 1'b1; ready = 1'b1;
    endtask

    initial begin
        void'($value$plusargs("bad=%s", bad));
        if ($test$plusargs("wave")) begin
            $dumpfile("build/hs.vcd");
            $dumpvars(0, tb_hs);
        end
        if (bad == "reset") valid = 1'b1;
        repeat (3) @(posedge clk);
        @(negedge clk) rst = 1'b0; valid = 1'b0;
        send(8'h11, 0);
        send(8'h22, 2);
        send(8'h33, 0);
        send(8'h44, bad == "wait" ? 9 : 1);
        if (bad == "x") begin @(negedge clk); ready = 1'bx; end
        @(negedge clk) valid = 1'b0; ready = 1'b0;
        repeat (2) @(negedge clk);
        $display("PASS  hs：4 个字节都送到了");
        $finish;
    end
endmodule
