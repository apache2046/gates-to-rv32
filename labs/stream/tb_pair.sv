// 上游对下游，两组：第一组的下游平时就举着 ready，第二组的下游先等 valid。各收 300 个，核对次序
`timescale 1ns/1ps
module tb_pair;
    logic       clk = 1'b0;
    logic       rst, want;
    logic       valid, ready, got, valid2, ready2, got2;
    logic [7:0] data, item, data2, item2;
    int         bad, bad2;                        // 监视器报了几处
    int         n, n2, idle, idle2;               // 各收到几个；各有几个周期没有动静
    string      why;                              // 第一个错误
    int         left;                             // 出错之后再跑几个周期，让波形上看得见后果

    sender                       s1 (.clk, .rst, .want, .valid, .ready, .data);
    receiver                     r1 (.clk, .rst, .valid, .ready, .data, .got, .item);
    hs_watch #(.NAME("第一组")) w1 (.clk, .rst, .valid, .ready, .data, .errors(bad));

    sender                       s2 (.clk, .rst, .want, .valid(valid2), .ready(ready2), .data(data2));
    receiver #(.SHY(1'b1))       r2 (.clk, .rst, .valid(valid2), .ready(ready2), .data(data2), .got(got2), .item(item2));
    hs_watch #(.NAME("第二组")) w2 (.clk, .rst, .valid(valid2), .ready(ready2), .data(data2), .errors(bad2));

    always #5 clk = ~clk;

    task automatic fail(input string s);
        if (left < 0) begin
            why  = s;
            left = 8;
        end
    endtask

    // 下游每记下一个数，就看是不是该来的那一个
    always @(negedge clk) begin
        if (rst) begin
            n = 0; n2 = 0; idle = 0; idle2 = 0; left = -1;
        end else begin
            idle  = got  ? 0 : idle + 1;
            idle2 = got2 ? 0 : idle2 + 1;
            if (got) begin
                n++;
                if (item !== 8'(n)) fail($sformatf("第一组：第 %0d 个数应当是 %h，下游记下的是 %h", n, 8'(n), item));
            end
            if (got2) begin
                n2++;
                if (item2 !== 8'(n2)) fail($sformatf("第二组：第 %0d 个数应当是 %h，下游记下的是 %h", n2, 8'(n2), item2));
            end
            if (bad + bad2 != 0) fail("线上违反了握手的规矩");
            if (idle >= 200 || idle2 >= 200)
                fail($sformatf("200 个周期没有动静：第一组收到 %0d 个，第二组收到 %0d 个", n, n2));
            if (left == 0)      $fatal(1, "%s", why);
            else if (left > 0)  left--;
        end
    end

    initial begin
        $dumpfile("build/pair.vcd");
        $dumpvars(0, tb_pair);
        rst = 1'b1; want = 1'b0;
        repeat (2) @(negedge clk);
        rst = 1'b0; want = 1'b1;
        repeat (30) @(negedge clk);               // 先一直有数，后面时有时无
        while (n < 300 || n2 < 300) begin
            want = 1'($urandom);
            @(negedge clk);
        end
        $display("PASS  pair：两组都收齐了，一个不丢、一个不重");
        $finish;
    end
endmodule
