// traffic 的测试台：不看里面有几个状态，只拿秒表量每盏灯亮了多久
`timescale 1ns/1ps
module tb_traffic;
    logic clk = 1'b0;
    logic rst, walk, green, yellow, red;

    traffic dut (.clk, .rst, .walk, .green, .yellow, .red);

    always #5 clk = ~clk;

    logic [2:0] now, was;               // {绿, 黄, 红}
    int         len = 0, want_len = 8, bad = 0, phases = 0, long_red = 0;
    logic       asked = 1'b0;           // 上一次红灯亮起之后，有没有人按过
    string      name;

    function automatic string lamp(input logic [2:0] g);
        case (g)
            3'b100:  lamp = "绿灯";
            3'b010:  lamp = "黄灯";
            3'b001:  lamp = "红灯";
            default: lamp = "？？";
        endcase
    endfunction

    task automatic fail(input string what);
        if (bad < 4) $display("  %0t ns：%s", $time, what);
        bad++;
    endtask

    // 每个周期看一眼：灯换了，就核对刚结束的那盏亮了多久、换得对不对
    task automatic step(input logic w);
        @(negedge clk) walk = w;
        @(posedge clk);
        if (w) asked = 1'b1;
        #1;
        now = {green, yellow, red};
        if ($countones(now) != 1) fail($sformatf("{green,yellow,red}=%b，应当恰好亮一盏", now));
        if (now === was) begin
            len++;
            if (len > 40) fail({lamp(was), "亮了 40 个周期还不换"});
        end else begin
            if (len != want_len) fail($sformatf("%s亮了 %0d 个周期，应当是 %0d", lamp(was), len, want_len));
            if (now !== {was[0], was[2:1]}) fail({lamp(was), "之后不应当是", lamp(now)});
            phases++;
            len = 1;
            case (now)
                3'b100:  want_len = 8;
                3'b010:  want_len = 2;
                default: begin
                    want_len = asked ? 10 : 6;
                    if (asked) long_red++;
                    asked = 1'b0;
                end
            endcase
        end
        was = now;
    endtask

    initial begin
        $timeformat(-9, 0, "", 0);
        $dumpfile("build/traffic.vcd");
        $dumpvars(0, tb_traffic);
        rst = 1'b1; walk = 1'b0;
        repeat (2) @(posedge clk);
        #1 was = {green, yellow, red};
        len = 1;                                // 复位撤销之前的这个周期已经是绿灯的第一个周期
        if (was !== 3'b100) fail("复位之后应当是绿灯");
        rst = 1'b0;
        repeat (3)  step(1'b0);
        step(1'b1);                             // 绿灯时有人按
        repeat (40) step(1'b0);
        while (bad == 0 && phases < 600) step($urandom_range(0, 19) == 0);
        if (bad != 0) begin
            $display("FAIL  traffic：灯的次序或时长不对");
            $fatal(1);
        end
        $display("PASS  traffic：核对了 %0d 次换灯，其中为行人延长的红灯 %0d 次", phases, long_red);
        $finish;
    end
endmodule
