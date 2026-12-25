// arb_rr 的测试台：0、1、2 号是普通的，3 号是急的。
//   先看两串有规律的：三个人一直举手；再加上 3 号隔一次来插一次队
//   然后随机两千次，查四件事：最多给一个人、不给没举手的人、有人举手就一定给出去、一直举着手的人最多让别人先走两次
`timescale 1ns/1ps
module tb_arb_rr;
    logic       clk = 1'b0, rst = 1'b1, take = 1'b1;
    logic [3:0] req = 4'd0, grant;
    always #5 clk = ~clk;
    arb_rr #(.N(4), .URGENT(4'b1000)) dut (.*);

    function automatic int who(input logic [3:0] g);
        who = g[0] ? 0 : g[1] ? 1 : g[2] ? 2 : g[3] ? 3 : -1;
    endfunction

    int missed [0:3] = '{0, 0, 0, 0};                 // 举着手，却眼看着别的普通人先拿到的次数
    always @(posedge clk) if (!rst) begin
        if ((grant & (grant - 4'd1)) !== 4'd0 || (grant & ~req) !== 4'd0 || (grant == 4'd0) !== (req == 4'd0))
            $fatal(1, "FAIL  arb_rr：req = %b，grant = %b", req, grant);
        for (int i = 0; i < 3; i++) begin
            if (!req[i] || (take && grant[i]))         missed[i] = 0;
            else if (take && grant[2:0] != 3'd0)       missed[i] = missed[i] + 1;
            if (missed[i] > 2) begin
                $display;
                $fatal(1, "FAIL  arb_rr：%0d 号一直举着手，已经眼看着别人先拿到 %0d 次", i, missed[i]);
            end
        end
    end

    int seed = 1;
    initial begin
        $dumpfile("build/arb_rr.vcd");
        $dumpvars(0, tb_arb_rr);
        repeat (2) @(posedge clk);
        @(negedge clk) rst = 1'b0;
        $write("0、1、2 号一直举手：");
        repeat (12) begin
            req = 4'b0111;
            #1 $write(" %0d", who(grant));
            @(negedge clk);
        end
        $write("\n3 号隔一次来插一次队：");
        for (int i = 0; i < 12; i++) begin
            req = (i % 2 == 0) ? 4'b1111 : 4'b0111;
            #1 $write(" %0d", who(grant));
            @(negedge clk);
        end
        $write("\n");
        repeat (2000) begin
            req  = 4'($random(seed)) | (req & ~(take ? grant : 4'd0));       // 举起来的手，没轮到就不放下
            take = ($random(seed) % 4 != 0);
            @(negedge clk);
        end
        $display("PASS  arb_rr");
        $finish;
    end
endmodule
