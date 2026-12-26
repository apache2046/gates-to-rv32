// USB 转串口的里面那一半，只有两根信号线。桥那头的电脑也在这里：测试台调用 send、expect_text，就像人坐在电脑前。
// 板子上的 U4 是 ft2232hl.sv，它的 64 只脚里包着这个模块。
// 收到的字打印出来；+uartlog=文件 另存一份。收到停止位不对的字节就报错：多半是波特率不对，或者线接反了。
`timescale 1ns/1ps
module usb_uart #(
    parameter int BAUD = 38_400,
    parameter bit SHOW = 1'b1
) (
    output logic txd,                        // 接芯片的 UART_RX
    input  wire  rxd                         // 接芯片的 UART_TX
);
    localparam realtime BIT = 1.0e9 / BAUD;
    logic [7:0] log [0:65535];               // 收到过的全部
    int         n = 0, heard = 0, fd = 0;    // 收到了几个；expect_text 找到哪里了
    string      path;
    initial begin
        txd = 1'b1;
        if ($value$plusargs("uartlog=%s", path)) fd = $fopen(path, "w");
    end

    task automatic send(input logic [7:0] b);
        begin
            txd = 1'b0;
            #(BIT);
            for (int i = 0; i < 8; i++) begin
                txd = b[i];
                #(BIT);
            end
            txd = 1'b1;
            #(BIT);
        end
    endtask
    task automatic send_text(input string s);
        for (int i = 0; i < s.len(); i++) send(s[i]);
    endtask
    task automatic send_file(input string file);                 // 比如一个映像，送给启动 ROM
        int f, c;
        begin
            f = $fopen(file, "rb");
            if (f == 0) $fatal(1, "FAIL  usb_uart：打不开 %s", file);
            c = $fgetc(f);
            while (c >= 0) begin
                send(c[7:0]);
                c = $fgetc(f);
            end
            $fclose(f);
        end
    endtask

    // 等到收到的内容里出现这段字，从上次等到的地方往后找。等太久就报错
    task automatic expect_text(input string s, input realtime limit);
        realtime t0;
        bit      found;
        begin
            t0    = $realtime;
            found = 1'b0;
            while (!found) begin
                for (int at = heard; !found && at + s.len() <= n; at++) begin
                    found = 1'b1;
                    for (int i = 0; i < s.len(); i++) if (log[at + i] !== s[i]) found = 1'b0;
                    if (found) heard = at + s.len();
                end
                if (!found) begin
                    if ($realtime - t0 > limit) $fatal(1, "FAIL  usb_uart：等了 %0.1f 毫秒，没有收到“%s”", limit / 1.0e6, s);
                    #(BIT);
                end
            end
        end
    endtask

    logic [7:0] b;
    initial forever begin
        @(negedge rxd);
        #(BIT / 2.0);
        if (rxd === 1'b0) begin                                  // 不是毛刺
            for (int i = 0; i < 8; i++) begin
                #(BIT);
                b[i] = rxd;
            end
            #(BIT);
            if (rxd !== 1'b1) $fatal(1, "FAIL  usb_uart：%0t，停止位不对，收到的是 %b", $realtime, b);
            log[n % 65536] = b;
            n++;
            if (SHOW) begin
                $write("%c", b);
                $fflush(1);                                      // 马上送出去：整块板要仿真好几分钟，坐在前面的人想看见它在说话
            end
            if (fd != 0) $fwrite(fd, "%c", b);
        end
    end
endmodule
