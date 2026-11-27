// 一个发送方，三种表现：守规矩的；等到一半把 valid 撤回的（+bad=hold）；等到一半改了数据的（+bad=data）。
//   make sva                 守规矩
//   make sva PLUS=+bad=hold  违反 p_hold
//   make sva PLUS=+bad=data  违反 p_data
`timescale 1ns/1ps
module tb_sva;
    logic       clk = 1'b0, rst = 1'b1, valid = 1'b0, ready = 1'b0;
    logic [7:0] data = 8'h00;

    hs_props props (.*);

    always #5 clk = ~clk;

    string bad = "none";
    int    done = 0;

    // 送一个字节：举起 valid，等 wait_cycles 拍之后对方才给 ready
    task automatic send(input logic [7:0] b, input int wait_cycles);
        @(negedge clk);
        valid = 1'b1; data = b; ready = 1'b0;
        for (int k = 0; k < wait_cycles; k++) begin
            @(negedge clk);
            if (k == 0 && bad == "hold") valid = 1'b0;      // 没被收下就撤回
            if (k == 0 && bad == "data") data  = ~b;        // 没被收下就改数据
        end
        valid = 1'b1; ready = 1'b1;
        @(negedge clk);
        valid = 1'b0; ready = 1'b0;
        done++;
    endtask

    initial begin
        void'($value$plusargs("bad=%s", bad));
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        send(8'h11, 0);
        send(8'h22, 2);
        send(8'h33, 1);
        repeat (2) @(posedge clk);
        $display("送了 %0d 个字节，三条断言都没有报错", done);
        $display("PASS  tb_sva");
        $finish;
    end
endmodule
