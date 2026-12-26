// 上电的头几毫秒：FPGA 去读 flash 的时候，flash 醒了没有？
// 数字仿真里也可以有电压：用 real 类型的变量，每微秒算一步。三个小模型各看各的门槛。
//   +slope=1.9    3.3 V 每毫秒升几伏
//   +chip=1       复位线上有复位芯片；0：只有一个上拉电阻
//   +trip=0.87    FPGA 的上电复位在几伏放手（手册 31 页：0.87 到 1.50，每颗芯片不一样）
//   +extra=0      靠上电复位自己开始的时候，FPGA 还会多等一会儿，手册没有说多久（配置指南 17 页），单位毫秒
`timescale 1ns/1ps

package say;
    task automatic log(input string s);
        $display("  %7.2f ms  %s", $realtime / 1.0e6, s);
    endtask
endpackage

// 复位芯片 APX803S-29SA：电源不到 2.93 V 就拉住；过了 2.93 V，再拉 240 ms
module watcher (input real vcc, inout wire reset_n);
    logic good = 1'b0;
    always begin
        wait (vcc >= 2.93);
        say::log("复位芯片：3.3 V 过了 2.93 V，开始数 240 ms");
        #(240_000_000.0) good = 1'b1;
        say::log("复位芯片：松手");
        wait (vcc < 2.93);
        good = 1'b0;
    end
    assign reset_n = (vcc > 1.0 && !good) ? 1'b0 : 1'bz;
endmodule

// flash：到 2.7 V 以后再过 20 µs 才听得见；醒来之前，数据线上什么也没有
module rom (input real vcc, input wire cs_n, input wire sck, input wire di, inout wire dq);
    localparam logic [63:0] HEAD = 64'hff_00_00_ff_7e_aa_99_7e;         // 位流开头的 8 个字节
    logic       awake = 1'b0, q = 1'b1, drive = 1'b0;
    logic [7:0] op;
    int         n = 0;
    always begin
        wait (vcc >= 2.7);
        #(20_000.0) awake = 1'b1;
        say::log("flash：电源到 2.7 V 又过了 20 µs，醒了");
        wait (vcc < 2.7);
        awake = 1'b0;
    end
    always @(negedge cs_n) begin
        n     = 0;
        drive = 1'b0;
        if (!awake) say::log($sformatf("flash：有人叫我，可是我只有 %.2f V", vcc));
    end
    always @(posedge cs_n) drive = 1'b0;
    always @(posedge sck) if (!cs_n && awake) begin
        if (n < 8) op = {op[6:0], di};
        n = n + 1;
    end
    always @(negedge sck) if (!cs_n && awake && op == 8'h0b && n >= 40) begin
        drive = 1'b1;
        q     = HEAD[63 - (n - 40) % 64];
    end
    assign dq = drive ? q : 1'bz;
endmodule

// FPGA 启动的那一小部分
module starter (input real vcc, input real trip, input real extra, input wire creset_b,
                output logic cs_n, output logic sck, output logic so, input wire si, output logic done);
    localparam realtime BIT = 83.0;                                  // 配置时钟大约 12 MHz
    logic [31:0] got;
    string       verdict;
    task automatic shift(input logic [7:0] d);
        for (int i = 7; i >= 0; i--) begin
            sck = 1'b0;
            so  = d[i];
            #(BIT / 2.0) sck = 1'b1;
            got = {got[30:0], si};
            #(BIT / 2.0);
        end
    endtask
    initial begin
        wait (vcc >= trip);
        say::log($sformatf("FPGA：3.3 V 到了 %.2f V，里面的上电复位放手", vcc));
    end
    always begin : run
        cs_n = 1'b1; sck = 1'b1; so = 1'b1; done = 1'b0;
        wait (vcc >= trip && creset_b === 1'b1);
        #(extra * 1.0e6);
        say::log("FPGA：CRESET_B 是高的，清空配置存储器，要 1.2 ms");
        #(1_200_000.0);
        say::log("FPGA：选中 flash，要位流");
        cs_n = 1'b0; #(BIT) shift(8'hab); #(BIT) cs_n = 1'b1;
        #(10_000.0);
        cs_n = 1'b0; #(BIT) shift(8'h0b);
        repeat (4 + 8) shift(8'h00);                                 // 三个字节地址，一个空字节，再读八个
        cs_n = 1'b1;
        done = (got == 32'h7e_aa_99_7e);
        if (done) verdict = "是位流";
        else      verdict = "不是位流的开头 7eaa997e，停在这里";
        say::log($sformatf("FPGA：读到 %h，%s", got, verdict));
        forever #(1.0e9);                                            // 没有人再拉一次 CRESET_B，就一直停着
    end
    always @(negedge creset_b) begin                                 // 随时被拉低，都从头再来
        disable run;
        say::log("FPGA：CRESET_B 被拉低，刚才的不算");
    end
endmodule

module tb_first;
    real slope = 1.9, trip = 0.87, extra = 0.0, v33 = 0.0;
    int  chip = 1;
    wire reset_n, cs_n, sck, so, si, done;
    initial begin
        void'($value$plusargs("slope=%f", slope));
        void'($value$plusargs("trip=%f", trip));
        void'($value$plusargs("extra=%f", extra));
        void'($value$plusargs("chip=%d", chip));
        if (chip != 0) $display("3.3 V 每毫秒升 %.2f V；复位线上有复位芯片", slope);
        else           $display("3.3 V 每毫秒升 %.2f V；复位线上只有一个上拉电阻", slope);
        while (v33 < 3.3) #(1_000.0) v33 = (v33 + slope * 1.0e-3 > 3.3) ? 3.3 : v33 + slope * 1.0e-3;
    end
    pullup (reset_n);                                                // R18，10 kΩ
    pullup (si);                                                     // 手册：SPI_SI 里面有上拉，没有人说话就读到 1
    watcher u7 (.vcc(chip != 0 ? v33 : 0.0), .reset_n(reset_n));
    starter u1 (.vcc(v33), .trip(trip), .extra(extra), .creset_b(reset_n), .cs_n(cs_n), .sck(sck), .so(so), .si(si), .done(done));
    rom     u2 (.vcc(v33), .cs_n(cs_n), .sck(sck), .di(so), .dq(si));
    initial begin
        #(260_000_000.0);
        if (done) $display("PASS  DONE 亮了");
        else      $display("FAIL  DONE 一直是暗的，要按一下复位键才会好");
        $finish(0);
    end
endmodule
